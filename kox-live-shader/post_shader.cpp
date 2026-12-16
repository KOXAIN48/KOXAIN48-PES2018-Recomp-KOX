#include "post_shader.h"

#if !defined(PES17_HAVE_VULKAN) || !defined(PES17_ANDROID)
VkImage vk::post_shader::Record(VkDevice, VkPhysicalDevice, VkCommandBuffer, uint32_t,
                                VkImage, uint32_t, uint32_t) { return VK_NULL_HANDLE; }
void vk::post_shader::Destroy(VkDevice) {}
#else

#include "util.h"
#include "../../log.h"
#ifdef PES17_ANDROID
#include "../../android/android.h"
#endif

#include <glslang/Public/ShaderLang.h>
#include <glslang/Public/ResourceLimits.h>
#include <SPIRV/GlslangToSpv.h>

#include <algorithm>
#include <array>
#include <cctype>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <sys/stat.h>
#include <vector>

namespace
{
    constexpr uint32_t kSlots = 2;
    constexpr uint32_t kMaxPasses = 8;
    constexpr uint32_t kMaxParameters = 16;
    constexpr VkFormat kFormat = VK_FORMAT_R8G8B8A8_UNORM;

    struct Parameter
    {
        std::string name;
        float initial = 1.0f, minimum = 0.0f, maximum = 2.0f, step = 0.01f;
    };
    struct Spec
    {
        std::string id, name, fragmentPath, fragmentSource, stamp;
        std::vector<Parameter> parameters;
    };
    struct Image
    {
        VkImage image = VK_NULL_HANDLE;
        VkDeviceMemory memory = VK_NULL_HANDLE;
        VkImageView view = VK_NULL_HANDLE;
        VkFramebuffer framebuffer = VK_NULL_HANDLE;
    };
    struct Pass
    {
        Spec spec;
        VkShaderModule fragment = VK_NULL_HANDLE;
        VkPipeline pipeline = VK_NULL_HANDLE;
        VkDescriptorSet sets[kSlots]{};
        Image output[kSlots];
        std::array<float, kMaxParameters> values{};
    };
    struct Config
    {
        bool enabled = false;
        std::vector<std::string> chain;
        std::map<std::string, std::map<std::string, float>> values;
    };
    struct Push
    {
        float width = 0, height = 0, time = 0, reserved = 0;
        float parameters[kMaxParameters]{};
    };
    struct State
    {
        bool tried = false, ready = false, enabled = false, compilerReady = false;
        VkDevice device = VK_NULL_HANDLE;
        VkPhysicalDevice physical = VK_NULL_HANDLE;
        VkSampler sampler = VK_NULL_HANDLE;
        VkDescriptorSetLayout setLayout = VK_NULL_HANDLE;
        VkDescriptorPool pool = VK_NULL_HANDLE;
        VkPipelineLayout pipelineLayout = VK_NULL_HANDLE;
        VkRenderPass renderPass = VK_NULL_HANDLE;
        VkShaderModule vertex = VK_NULL_HANDLE;
        uint32_t width = 0, height = 0, pollFrames = 0;
        uint64_t frame = 0;
        std::string root, configPath, signature;
        std::vector<Pass> passes;
        std::map<VkImage, VkImageView> sourceViews;
    } g;

    std::string Lower(std::string value)
    {
        std::transform(value.begin(), value.end(), value.begin(),
                       [](unsigned char c) { return char(std::tolower(c)); });
        return value;
    }
    std::string Trim(std::string value)
    {
        const size_t first = value.find_first_not_of(" \t\r\n");
        if (first == std::string::npos) return {};
        const size_t last = value.find_last_not_of(" \t\r\n");
        return value.substr(first, last - first + 1);
    }
    bool Check(VkResult result, const char* operation)
    {
        if (result == VK_SUCCESS) return true;
        LOGW("KOX shader: %s failed (%d)", operation, int(result));
        return false;
    }
    bool ReadText(const std::string& path, std::string& out)
    {
        std::ifstream file(path, std::ios::binary);
        if (!file) return false;
        std::ostringstream stream;
        stream << file.rdbuf();
        out = stream.str();
        return !out.empty() && out.size() <= (512u << 10);
    }
    uint64_t Modified(const std::string& path)
    {
        struct stat st{};
        if (stat(path.c_str(), &st) != 0) return 0;
        return uint64_t(st.st_mtime) * 1000000000ull + uint64_t(st.st_mtim.tv_nsec);
    }
    std::vector<std::string> Split(const std::string& value, char delimiter)
    {
        std::vector<std::string> result;
        std::stringstream stream(value);
        std::string item;
        while (std::getline(stream, item, delimiter))
        {
            item = Trim(item);
            if (!item.empty()) result.push_back(item);
        }
        return result;
    }
    bool SafeId(const std::string& id)
    {
        return !id.empty() && id.size() <= 48 &&
               std::all_of(id.begin(), id.end(), [](unsigned char c) {
                   return std::isalnum(c) || c == '_' || c == '-';
               });
    }
    float Number(const std::string& value, float fallback)
    {
        char* end = nullptr;
        const float parsed = std::strtof(value.c_str(), &end);
        return end == value.c_str() ? fallback : parsed;
    }

    bool Compile(EShLanguage stage, const std::string& source,
                 std::vector<uint32_t>& spirv, std::string& error)
    {
        const char* text = source.c_str();
        const int length = int(source.size());
        glslang::TShader shader(stage);
        shader.setStringsWithLengths(&text, &length, 1);
        shader.setEnvInput(glslang::EShSourceGlsl, stage, glslang::EShClientVulkan, 100);
        shader.setEnvClient(glslang::EShClientVulkan, glslang::EShTargetVulkan_1_1);
        shader.setEnvTarget(glslang::EShTargetSpv, glslang::EShTargetSpv_1_3);
        const EShMessages messages = static_cast<EShMessages>(EShMsgSpvRules | EShMsgVulkanRules);
        if (!shader.parse(GetDefaultResources(), 450, false, messages))
        {
            error = shader.getInfoLog();
            return false;
        }
        glslang::TProgram program;
        program.addShader(&shader);
        if (!program.link(messages))
        {
            error = program.getInfoLog();
            return false;
        }
        auto* intermediate = program.getIntermediate(stage);
        if (!intermediate) { error = "no shader intermediate"; return false; }
        glslang::GlslangToSpv(*intermediate, spirv);
        if (spirv.empty()) { error = "compiler returned empty SPIR-V"; return false; }
        return true;
    }
    VkShaderModule Module(const std::vector<uint32_t>& code)
    {
        VkShaderModuleCreateInfo info{ VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO };
        info.codeSize = code.size() * sizeof(uint32_t);
        info.pCode = code.data();
        VkShaderModule module = VK_NULL_HANDLE;
        return Check(vkCreateShaderModule(g.device, &info, nullptr, &module), "shader module")
            ? module : VK_NULL_HANDLE;
    }
    VkImageView MakeView(VkImage image)
    {
        VkImageViewCreateInfo info{ VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO };
        info.image = image;
        info.viewType = VK_IMAGE_VIEW_TYPE_2D;
        info.format = kFormat;
        info.subresourceRange = { VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1 };
        VkImageView view = VK_NULL_HANDLE;
        return Check(vkCreateImageView(g.device, &info, nullptr, &view), "image view") ? view : VK_NULL_HANDLE;
    }
    void DestroyImage(Image& image)
    {
        if (image.framebuffer) vkDestroyFramebuffer(g.device, image.framebuffer, nullptr);
        if (image.view) vkDestroyImageView(g.device, image.view, nullptr);
        if (image.image) vkDestroyImage(g.device, image.image, nullptr);
        if (image.memory) vkFreeMemory(g.device, image.memory, nullptr);
        image = {};
    }
    bool MakeImage(Image& out, uint32_t width, uint32_t height)
    {
        VkImageCreateInfo info{ VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO };
        info.imageType = VK_IMAGE_TYPE_2D;
        info.format = kFormat;
        info.extent = { width, height, 1 };
        info.mipLevels = info.arrayLayers = 1;
        info.samples = VK_SAMPLE_COUNT_1_BIT;
        info.tiling = VK_IMAGE_TILING_OPTIMAL;
        info.usage = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT | VK_IMAGE_USAGE_SAMPLED_BIT |
                     VK_IMAGE_USAGE_TRANSFER_SRC_BIT;
        info.initialLayout = VK_IMAGE_LAYOUT_UNDEFINED;
        if (!Check(vkCreateImage(g.device, &info, nullptr, &out.image), "output image")) return false;
        VkMemoryRequirements needs{};
        vkGetImageMemoryRequirements(g.device, out.image, &needs);
        VkPhysicalDeviceMemoryProperties memory{};
        // The memory properties are queried by the caller's physical device in Resize.
        vkGetPhysicalDeviceMemoryProperties(g.physical, &memory);
        VkMemoryAllocateInfo allocate{ VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO };
        allocate.allocationSize = needs.size;
        allocate.memoryTypeIndex = vk::util::FindMemory(memory, needs.memoryTypeBits,
                                                        VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT);
        if (allocate.memoryTypeIndex == UINT32_MAX ||
            !Check(vkAllocateMemory(g.device, &allocate, nullptr, &out.memory), "output memory") ||
            !Check(vkBindImageMemory(g.device, out.image, out.memory, 0), "bind output memory"))
            return false;
        out.view = MakeView(out.image);
        if (!out.view) return false;
        VkFramebufferCreateInfo framebuffer{ VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO };
        framebuffer.renderPass = g.renderPass;
        framebuffer.attachmentCount = 1;
        framebuffer.pAttachments = &out.view;
        framebuffer.width = width;
        framebuffer.height = height;
        framebuffer.layers = 1;
        return Check(vkCreateFramebuffer(g.device, &framebuffer, nullptr, &out.framebuffer), "framebuffer");
    }
    void DestroyPasses()
    {
        if (g.pool) vkDestroyDescriptorPool(g.device, g.pool, nullptr);
        g.pool = VK_NULL_HANDLE;
        for (Pass& pass : g.passes)
        {
            for (Image& image : pass.output) DestroyImage(image);
            if (pass.pipeline) vkDestroyPipeline(g.device, pass.pipeline, nullptr);
            if (pass.fragment) vkDestroyShaderModule(g.device, pass.fragment, nullptr);
        }
        g.passes.clear();
        g.width = g.height = 0;
    }
    VkRenderPass MakeRenderPass()
    {
        VkAttachmentDescription attachment{};
        attachment.format = kFormat;
        attachment.samples = VK_SAMPLE_COUNT_1_BIT;
        attachment.loadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE;
        attachment.storeOp = VK_ATTACHMENT_STORE_OP_STORE;
        attachment.stencilLoadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE;
        attachment.stencilStoreOp = VK_ATTACHMENT_STORE_OP_DONT_CARE;
        attachment.initialLayout = VK_IMAGE_LAYOUT_UNDEFINED;
        attachment.finalLayout = VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL;
        VkAttachmentReference colour{ 0, VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL };
        VkSubpassDescription subpass{};
        subpass.pipelineBindPoint = VK_PIPELINE_BIND_POINT_GRAPHICS;
        subpass.colorAttachmentCount = 1;
        subpass.pColorAttachments = &colour;
        VkSubpassDependency dependencies[2]{};
        dependencies[0].srcSubpass = VK_SUBPASS_EXTERNAL;
        dependencies[0].dstSubpass = 0;
        dependencies[0].srcStageMask = VK_PIPELINE_STAGE_FRAGMENT_SHADER_BIT | VK_PIPELINE_STAGE_TRANSFER_BIT;
        dependencies[0].dstStageMask = VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT;
        dependencies[0].dstAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT;
        dependencies[1].srcSubpass = 0;
        dependencies[1].dstSubpass = VK_SUBPASS_EXTERNAL;
        dependencies[1].srcStageMask = VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT;
        dependencies[1].srcAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT;
        dependencies[1].dstStageMask = VK_PIPELINE_STAGE_FRAGMENT_SHADER_BIT | VK_PIPELINE_STAGE_TRANSFER_BIT;
        dependencies[1].dstAccessMask = VK_ACCESS_SHADER_READ_BIT | VK_ACCESS_TRANSFER_READ_BIT;
        VkRenderPassCreateInfo info{ VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO };
        info.attachmentCount = 1;
        info.pAttachments = &attachment;
        info.subpassCount = 1;
        info.pSubpasses = &subpass;
        info.dependencyCount = 2;
        info.pDependencies = dependencies;
        VkRenderPass pass = VK_NULL_HANDLE;
        return Check(vkCreateRenderPass(g.device, &info, nullptr, &pass), "render pass") ? pass : VK_NULL_HANDLE;
    }
    VkPipeline MakePipeline(VkShaderModule fragment)
    {
        VkPipelineShaderStageCreateInfo stages[2]{};
        stages[0] = { VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, nullptr, 0,
                      VK_SHADER_STAGE_VERTEX_BIT, g.vertex, "main", nullptr };
        stages[1] = { VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, nullptr, 0,
                      VK_SHADER_STAGE_FRAGMENT_BIT, fragment, "main", nullptr };
        VkPipelineVertexInputStateCreateInfo vertex{ VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO };
        VkPipelineInputAssemblyStateCreateInfo assembly{ VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO };
        assembly.topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_STRIP;
        VkPipelineViewportStateCreateInfo viewport{ VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO };
        viewport.viewportCount = viewport.scissorCount = 1;
        VkPipelineRasterizationStateCreateInfo raster{ VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO };
        raster.polygonMode = VK_POLYGON_MODE_FILL;
        raster.cullMode = VK_CULL_MODE_NONE;
        raster.frontFace = VK_FRONT_FACE_CLOCKWISE;
        raster.lineWidth = 1.0f;
        VkPipelineMultisampleStateCreateInfo multisample{ VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO };
        multisample.rasterizationSamples = VK_SAMPLE_COUNT_1_BIT;
        VkPipelineColorBlendAttachmentState blendAttachment{};
        blendAttachment.colorWriteMask = VK_COLOR_COMPONENT_R_BIT | VK_COLOR_COMPONENT_G_BIT |
                                         VK_COLOR_COMPONENT_B_BIT | VK_COLOR_COMPONENT_A_BIT;
        VkPipelineColorBlendStateCreateInfo blend{ VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO };
        blend.attachmentCount = 1;
        blend.pAttachments = &blendAttachment;
        const VkDynamicState dynamicStates[] = { VK_DYNAMIC_STATE_VIEWPORT, VK_DYNAMIC_STATE_SCISSOR };
        VkPipelineDynamicStateCreateInfo dynamic{ VK_STRUCTURE_TYPE_PIPELINE_DYNAMIC_STATE_CREATE_INFO };
        dynamic.dynamicStateCount = 2;
        dynamic.pDynamicStates = dynamicStates;
        VkGraphicsPipelineCreateInfo info{ VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO };
        info.stageCount = 2;
        info.pStages = stages;
        info.pVertexInputState = &vertex;
        info.pInputAssemblyState = &assembly;
        info.pViewportState = &viewport;
        info.pRasterizationState = &raster;
        info.pMultisampleState = &multisample;
        info.pColorBlendState = &blend;
        info.pDynamicState = &dynamic;
        info.layout = g.pipelineLayout;
        info.renderPass = g.renderPass;
        VkPipeline pipeline = VK_NULL_HANDLE;
        return Check(vkCreateGraphicsPipelines(g.device, VK_NULL_HANDLE, 1, &info, nullptr, &pipeline),
                     "graphics pipeline") ? pipeline : VK_NULL_HANDLE;
    }
    bool Setup(VkDevice device)
    {
        g.device = device;
        if (!glslang::InitializeProcess()) { LOGW("KOX shader: glslang initialization failed"); return false; }
        g.compilerReady = true;

        const char* vertexSource = R"glsl(#version 450
layout(location=0) out vec2 vTexCoord;
void main() {
    const vec2 positions[4] = vec2[4](vec2(-1.0,-1.0), vec2(1.0,-1.0),
                                      vec2(-1.0, 1.0), vec2(1.0, 1.0));
    const vec2 texcoords[4] = vec2[4](vec2(0.0,0.0), vec2(1.0,0.0),
                                      vec2(0.0,1.0), vec2(1.0,1.0));
    gl_Position = vec4(positions[gl_VertexIndex], 0.0, 1.0);
    vTexCoord = texcoords[gl_VertexIndex];
})glsl";
        std::vector<uint32_t> vertexCode;
        std::string error;
        if (!Compile(EShLangVertex, vertexSource, vertexCode, error))
        {
            LOGW("KOX shader: built-in vertex compile failed: %s", error.c_str());
            return false;
        }
        g.vertex = Module(vertexCode);
        if (!g.vertex) return false;

        VkSamplerCreateInfo sampler{ VK_STRUCTURE_TYPE_SAMPLER_CREATE_INFO };
        sampler.magFilter = sampler.minFilter = VK_FILTER_LINEAR;
        sampler.mipmapMode = VK_SAMPLER_MIPMAP_MODE_NEAREST;
        sampler.addressModeU = sampler.addressModeV = sampler.addressModeW = VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE;
        sampler.maxLod = 0.0f;
        if (!Check(vkCreateSampler(device, &sampler, nullptr, &g.sampler), "sampler")) return false;

        VkDescriptorSetLayoutBinding binding{};
        binding.binding = 0;
        binding.descriptorType = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER;
        binding.descriptorCount = 1;
        binding.stageFlags = VK_SHADER_STAGE_FRAGMENT_BIT;
        VkDescriptorSetLayoutCreateInfo setInfo{ VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO };
        setInfo.bindingCount = 1;
        setInfo.pBindings = &binding;
        if (!Check(vkCreateDescriptorSetLayout(device, &setInfo, nullptr, &g.setLayout), "descriptor layout")) return false;

        VkPushConstantRange push{ VK_SHADER_STAGE_FRAGMENT_BIT, 0, sizeof(Push) };
        VkPipelineLayoutCreateInfo layout{ VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO };
        layout.setLayoutCount = 1;
        layout.pSetLayouts = &g.setLayout;
        layout.pushConstantRangeCount = 1;
        layout.pPushConstantRanges = &push;
        if (!Check(vkCreatePipelineLayout(device, &layout, nullptr, &g.pipelineLayout), "pipeline layout")) return false;
        g.renderPass = MakeRenderPass();
        if (!g.renderPass) return false;
        g.ready = true;
        LOGI("KOX shader: runtime GLSL compiler ready");
        return true;
    }

    bool ParseSpec(const std::string& root, const std::string& id, Spec& spec)
    {
        if (!SafeId(id)) return false;
        const std::string dir = root + "/" + id;
        const std::string iniPath = dir + "/shader.ini";
        std::string ini;
        if (!ReadText(iniPath, ini)) return false;
        spec.id = id;
        spec.name = id;
        spec.fragmentPath = dir + "/fragment.glsl";
        std::string section;
        std::istringstream lines(ini);
        std::string line;
        while (std::getline(lines, line))
        {
            line = Trim(line);
            if (line.empty() || line[0] == ';' || line[0] == '#') continue;
            if (line.front() == '[' && line.back() == ']') { section = Lower(Trim(line.substr(1, line.size()-2))); continue; }
            const size_t eq = line.find('=');
            if (eq == std::string::npos) continue;
            const std::string key = Trim(line.substr(0, eq));
            const std::string value = Trim(line.substr(eq + 1));
            if (section == "shader")
            {
                if (Lower(key) == "name") spec.name = value;
                else if (Lower(key) == "fragment") spec.fragmentPath = dir + "/" + value;
            }
            else if (section == "parameters" && spec.parameters.size() < kMaxParameters)
            {
                const auto fields = Split(value, ',');
                if (fields.empty()) continue;
                Parameter p;
                p.name = key;
                p.initial = Number(fields[0], 1.0f);
                if (fields.size() > 1) p.minimum = Number(fields[1], 0.0f);
                if (fields.size() > 2) p.maximum = Number(fields[2], 2.0f);
                if (fields.size() > 3) p.step = Number(fields[3], 0.01f);
                p.minimum = std::min(p.minimum, p.maximum);
                p.maximum = std::max(p.minimum, p.maximum);
                p.step = std::max(0.0001f, p.step);
                spec.parameters.push_back(p);
            }
        }
        if (spec.fragmentPath.find(dir + "/") != 0) return false;
        if (!ReadText(spec.fragmentPath, spec.fragmentSource)) return false;
        spec.stamp = std::to_string(Modified(iniPath)) + ":" + std::to_string(Modified(spec.fragmentPath));
        return true;
    }
    Config ReadConfig(const std::string& path)
    {
        Config config;
        std::ifstream file(path);
        if (!file) return config;
        std::string section, line;
        while (std::getline(file, line))
        {
            line = Trim(line);
            if (line.empty() || line[0] == ';' || line[0] == '#') continue;
            if (line.front() == '[' && line.back() == ']') { section = Lower(Trim(line.substr(1, line.size()-2))); continue; }
            const size_t eq = line.find('=');
            if (eq == std::string::npos) continue;
            const std::string key = Trim(line.substr(0, eq));
            const std::string value = Trim(line.substr(eq + 1));
            if (section.empty() && Lower(key) == "enabled") config.enabled = value == "1" || Lower(value) == "true";
            else if (section.empty() && Lower(key) == "chain") config.chain = Split(value, ',');
            else if (!section.empty()) config.values[section][Lower(key)] = Number(value, 0.0f);
        }
        if (config.chain.size() > kMaxPasses) config.chain.resize(kMaxPasses);
        return config;
    }
    void SetParameterValues(Pass& pass, const Config& config)
    {
        const auto found = config.values.find(Lower(pass.spec.id));
        for (size_t i = 0; i < pass.spec.parameters.size(); i++)
        {
            const Parameter& parameter = pass.spec.parameters[i];
            float value = parameter.initial;
            if (found != config.values.end())
            {
                const auto item = found->second.find(Lower(parameter.name));
                if (item != found->second.end()) value = item->second;
            }
            pass.values[i] = std::clamp(value, parameter.minimum, parameter.maximum);
        }
    }
    void Resize(uint32_t width, uint32_t height)
    {
        if (g.width == width && g.height == height) return;
        vkDeviceWaitIdle(g.device);
        for (Pass& pass : g.passes)
            for (Image& image : pass.output) DestroyImage(image);
        g.width = g.height = 0;
        for (Pass& pass : g.passes)
            for (Image& image : pass.output)
                if (!MakeImage(image, width, height)) return;
        for (size_t i = 0; i < g.passes.size(); i++)
        {
            for (uint32_t slot = 0; slot < kSlots; slot++)
            {
                const VkImageView input = i ? g.passes[i-1].output[slot].view : VK_NULL_HANDLE;
                if (!input) continue;
                VkDescriptorImageInfo image{ g.sampler, input, VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL };
                VkWriteDescriptorSet write{ VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET };
                write.dstSet = g.passes[i].sets[slot];
                write.dstBinding = 0;
                write.descriptorCount = 1;
                write.descriptorType = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER;
                write.pImageInfo = &image;
                vkUpdateDescriptorSets(g.device, 1, &write, 0, nullptr);
            }
        }
        g.width = width;
        g.height = height;
    }
    bool BuildChain(const std::vector<Spec>& specs)
    {
        DestroyPasses();
        if (specs.empty()) return true;
        VkDescriptorPoolSize size{ VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER, uint32_t(specs.size()) * kSlots };
        VkDescriptorPoolCreateInfo pool{ VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO };
        pool.maxSets = uint32_t(specs.size()) * kSlots;
        pool.poolSizeCount = 1;
        pool.pPoolSizes = &size;
        if (!Check(vkCreateDescriptorPool(g.device, &pool, nullptr, &g.pool), "descriptor pool")) return false;

        for (const Spec& spec : specs)
        {
            Pass pass;
            pass.spec = spec;
            std::vector<uint32_t> code;
            std::string error;
            if (!Compile(EShLangFragment, spec.fragmentSource, code, error))
            {
                LOGW("KOX shader: %s compile failed: %s", spec.id.c_str(), error.c_str());
                DestroyPasses();
                return false;
            }
            pass.fragment = Module(code);
            if (!pass.fragment) { DestroyPasses(); return false; }
            pass.pipeline = MakePipeline(pass.fragment);
            if (!pass.pipeline) { vkDestroyShaderModule(g.device, pass.fragment, nullptr); DestroyPasses(); return false; }

            VkDescriptorSetLayout layouts[kSlots] = { g.setLayout, g.setLayout };
            VkDescriptorSetAllocateInfo allocate{ VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO };
            allocate.descriptorPool = g.pool;
            allocate.descriptorSetCount = kSlots;
            allocate.pSetLayouts = layouts;
            if (!Check(vkAllocateDescriptorSets(g.device, &allocate, pass.sets), "shader descriptor sets"))
            {
                vkDestroyPipeline(g.device, pass.pipeline, nullptr);
                vkDestroyShaderModule(g.device, pass.fragment, nullptr);
                DestroyPasses();
                return false;
            }
            g.passes.push_back(std::move(pass));
        }
        return true;
    }
    VkImageView SourceView(VkImage source)
    {
        auto& view = g.sourceViews[source];
        if (!view) view = MakeView(source);
        return view;
    }
    void Draw(VkCommandBuffer commands, Pass& pass, uint32_t slot, uint32_t width, uint32_t height)
    {
        VkRenderPassBeginInfo begin{ VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO };
        begin.renderPass = g.renderPass;
        begin.framebuffer = pass.output[slot].framebuffer;
        begin.renderArea = { {0,0}, {width,height} };
        vkCmdBeginRenderPass(commands, &begin, VK_SUBPASS_CONTENTS_INLINE);
        const VkViewport viewport{0.0f,0.0f,float(width),float(height),0.0f,1.0f};
        const VkRect2D scissor{{0,0},{width,height}};
        vkCmdSetViewport(commands,0,1,&viewport);
        vkCmdSetScissor(commands,0,1,&scissor);
        vkCmdBindPipeline(commands,VK_PIPELINE_BIND_POINT_GRAPHICS,pass.pipeline);
        vkCmdBindDescriptorSets(commands,VK_PIPELINE_BIND_POINT_GRAPHICS,g.pipelineLayout,0,1,
                                &pass.sets[slot],0,nullptr);
        Push push;
        push.width = float(width);
        push.height = float(height);
        push.time = float(g.frame) / 60.0f;
        for (size_t i=0;i<kMaxParameters;i++) push.parameters[i]=pass.values[i];
        vkCmdPushConstants(commands,g.pipelineLayout,VK_SHADER_STAGE_FRAGMENT_BIT,0,sizeof(push),&push);
        vkCmdDraw(commands,4,1,0,0);
        vkCmdEndRenderPass(commands);
    }
    void Refresh(VkDevice device, VkPhysicalDevice physical)
    {
        if (++g.pollFrames % 30) return;
        g.device = device;
        g.physical = physical;
#ifdef PES17_ANDROID
        const std::string base = android::GetPaths().external + "/PES2018";
#else
        const char* custom = std::getenv("PES17_SHADER_DIR");
        const std::string base = custom && *custom ? custom : "PES2018";
#endif
        g.root = base + "/SHADERS";
        g.configPath = base + "/config/shader_settings.ini";
        const Config config = ReadConfig(g.configPath);
        std::vector<Spec> specs;
        std::string signature;
        for (const std::string& id : config.chain)
        {
            Spec spec;
            if (!ParseSpec(g.root, id, spec))
            {
                LOGW("KOX shader: skipped invalid shader folder '%s'", id.c_str());
                continue;
            }
            signature += id + ":" + spec.stamp + "|";
            specs.push_back(std::move(spec));
        }
        if (signature != g.signature)
        {
            vkDeviceWaitIdle(device);
            if (BuildChain(specs))
            {
                g.signature = signature;
                LOGI("KOX shader: loaded %u effect(s)", uint32_t(g.passes.size()));
            }
            else
                LOGW("KOX shader: chain rebuild failed; effects disabled until next refresh");
        }
        g.enabled = config.enabled && !g.passes.empty();
        for (Pass& pass : g.passes) SetParameterValues(pass, config);
    }
}

VkImage vk::post_shader::Record(VkDevice device, VkPhysicalDevice physical, VkCommandBuffer commands,
                                uint32_t slot, VkImage source, uint32_t width, uint32_t height)
{
    if (!g.tried)
    {
        g.tried = true;
        if (!Setup(device)) { g.ready = false; return VK_NULL_HANDLE; }
    }
    if (!g.ready || slot >= kSlots || !source || !width || !height) return VK_NULL_HANDLE;
    Refresh(device, physical);
    if (!g.enabled || g.passes.empty()) return VK_NULL_HANDLE;
    Resize(width, height);
    if (g.width != width || g.height != height) return VK_NULL_HANDLE;

    VkImageView sourceView = SourceView(source);
    if (!sourceView) return VK_NULL_HANDLE;
    VkDescriptorImageInfo image{ g.sampler, sourceView, VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL };
    VkWriteDescriptorSet write{ VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET };
    write.dstSet = g.passes.front().sets[slot];
    write.dstBinding = 0;
    write.descriptorCount = 1;
    write.descriptorType = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER;
    write.pImageInfo = &image;
    vkUpdateDescriptorSets(device, 1, &write, 0, nullptr);

    vk::util::Barrier(commands, source, VK_IMAGE_ASPECT_COLOR_BIT,
                      VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL,
                      VK_ACCESS_TRANSFER_READ_BIT, VK_ACCESS_SHADER_READ_BIT,
                      VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_FRAGMENT_SHADER_BIT);
    for (Pass& pass : g.passes) Draw(commands, pass, slot, width, height);
    // The renderer owns the source image and expects it back in TRANSFER_SRC layout.
    vk::util::Barrier(commands, source, VK_IMAGE_ASPECT_COLOR_BIT,
                      VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,
                      VK_ACCESS_SHADER_READ_BIT, VK_ACCESS_TRANSFER_READ_BIT,
                      VK_PIPELINE_STAGE_FRAGMENT_SHADER_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT);
    Image& final = g.passes.back().output[slot];
    vk::util::Barrier(commands, final.image, VK_IMAGE_ASPECT_COLOR_BIT,
                      VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,
                      VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT | VK_ACCESS_SHADER_READ_BIT,
                      VK_ACCESS_TRANSFER_READ_BIT,
                      VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT | VK_PIPELINE_STAGE_FRAGMENT_SHADER_BIT,
                      VK_PIPELINE_STAGE_TRANSFER_BIT);
    ++g.frame;
    return final.image;
}

void vk::post_shader::Destroy(VkDevice device)
{
    if (!device) return;
    g.device = device;
    DestroyPasses();
    for (auto& [image, view] : g.sourceViews)
        if (view) vkDestroyImageView(device, view, nullptr);
    g.sourceViews.clear();
    if (g.vertex) vkDestroyShaderModule(device, g.vertex, nullptr);
    if (g.renderPass) vkDestroyRenderPass(device, g.renderPass, nullptr);
    if (g.pipelineLayout) vkDestroyPipelineLayout(device, g.pipelineLayout, nullptr);
    if (g.setLayout) vkDestroyDescriptorSetLayout(device, g.setLayout, nullptr);
    if (g.sampler) vkDestroySampler(device, g.sampler, nullptr);
    if (g.compilerReady) glslang::FinalizeProcess();
    g = State{};
}
#endif
