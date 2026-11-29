#pragma once
#include "loader.h"
#include <cstdint>

// External fragment-shader chain used by the Vulkan presenter.
// Shader source is GLSL 450, compiled to SPIR-V at runtime with glslang.
namespace vk::post_shader
{
    VkImage Record(VkDevice device, VkPhysicalDevice physical, VkCommandBuffer commands,
                   uint32_t slot, VkImage source, uint32_t width, uint32_t height);
    void Destroy(VkDevice device);
}
