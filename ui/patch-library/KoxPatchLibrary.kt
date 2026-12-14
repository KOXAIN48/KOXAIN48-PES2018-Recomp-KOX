package com.pes2017.recomp.patch

import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.Properties
import java.util.UUID

/**
 * KOX multi-patch library core.
 *
 * Each imported patch remains in its own directory. The library index stores
 * enabled state and order; applying a library never edits the source patch.
 * This first layer deliberately imports extracted folders only. Archive
 * import is left to the existing PatchSource/ArchiveSource pipeline.
 */
class KoxPatchLibrary(private val root: File) {
    data class Patch(
        val id: String,
        val name: String,
        val directory: File,
        val enabled: Boolean,
        val order: Int,
        val cpks: List<String>,
        val hasDpFileList: Boolean,
    )

    data class Conflict(val cpkName: String, val winnerPatch: String, val shadowedPatches: List<String>)

    data class Snapshot(val patches: List<Patch>, val conflicts: List<Conflict>) {
        val enabledCpkCount: Int get() = patches.filter { it.enabled }.sumOf { it.cpks.size }
    }

    private val index = File(root, "library.properties")

    init {
        if (!root.exists() && !root.mkdirs()) error("Cannot create patch library: ${root.path}")
        if (!root.isDirectory) error("Patch library path is not a directory: ${root.path}")
    }

    @Synchronized
    fun snapshot(): Snapshot {
        val props = readIndex()
        val patches = props.stringPropertyNames()
            .filter { it.startsWith("patch.") && it.endsWith(".name") }
            .mapNotNull { key ->
                val id = key.removePrefix("patch.").removeSuffix(".name")
                val dir = File(root, id)
                if (!dir.isDirectory) return@mapNotNull null
                val cpks = dir.listFiles().orEmpty()
                    .filter { it.isFile && it.extension.equals("cpk", true) }
                    .map { it.name }
                    .sortedBy { it.lowercase() }
                Patch(
                    id = id,
                    name = props.getProperty(key, id),
                    directory = dir,
                    enabled = props.getProperty("patch.$id.enabled", "true").toBoolean(),
                    order = props.getProperty("patch.$id.order", "0").toIntOrNull() ?: 0,
                    cpks = cpks,
                    hasDpFileList = File(dir, "DpFileList.bin").isFile,
                )
            }.sortedWith(compareBy<Patch> { it.order }.thenBy { it.name.lowercase() })
        return Snapshot(patches, findConflicts(patches.filter { it.enabled }))
    }

    /** Imports an already-extracted patch folder without touching game files. */
    @Synchronized
    fun importFolder(source: File, displayName: String = source.name): Patch {
        require(source.isDirectory) { "Choose an extracted patch folder." }
        val files = source.walkTopDown().filter { it.isFile }.toList()
        val cpks = files.filter { it.extension.equals("cpk", true) }
        require(cpks.isNotEmpty()) { "No CPK files found in this patch folder." }
        val names = cpks.map { it.name.lowercase() }
        require(names.size == names.toSet().size) { "Duplicate CPK filename inside the patch." }

        val id = UUID.randomUUID().toString()
        val target = File(root, id)
        check(target.mkdirs()) { "Cannot create patch library entry." }
        try {
            cpks.forEach { sourceFile ->
                val destination = File(target, sourceFile.name)
                FileInputStream(sourceFile).use { input ->
                    FileOutputStream(destination).use { output -> input.copyTo(output) }
                }
            }
            val dp = files.firstOrNull { it.name.equals("DpFileList.bin", true) }
            if (dp != null) {
                FileInputStream(dp).use { input ->
                    FileOutputStream(File(target, "DpFileList.bin")).use { output -> input.copyTo(output) }
                }
                validatePatchDpFileList(File(target, "DpFileList.bin"), cpks.map { it.name })
            }
            val props = readIndex()
            val maxOrder = props.stringPropertyNames()
                .filter { it.startsWith("patch.") && it.endsWith(".order") }
                .mapNotNull { props.getProperty(it)?.toIntOrNull() }
                .maxOrNull() ?: -1
            props.setProperty("patch.$id.name", displayName.ifBlank { source.name })
            props.setProperty("patch.$id.enabled", "true")
            props.setProperty("patch.$id.order", (maxOrder + 1).toString())
            writeIndex(props)
        } catch (t: Throwable) {
            target.deleteRecursively()
            throw t
        }
        return snapshot().patches.first { it.id == id }
    }

    @Synchronized
    fun setEnabled(id: String, enabled: Boolean) {
        val props = readIndex()
        require(props.getProperty("patch.$id.name") != null) { "Patch not found." }
        props.setProperty("patch.$id.enabled", enabled.toString())
        writeIndex(props)
    }

    @Synchronized
    fun move(id: String, delta: Int) {
        require(delta == -1 || delta == 1) { "Move must be one position." }
        val patches = snapshot().patches.toMutableList()
        val from = patches.indexOfFirst { it.id == id }
        require(from >= 0) { "Patch not found." }
        val to = (from + delta).coerceIn(0, patches.lastIndex)
        if (from == to) return
        val item = patches.removeAt(from)
        patches.add(to, item)
        val props = readIndex()
        patches.forEachIndexed { i, patch -> props.setProperty("patch.${patch.id}.order", i.toString()) }
        writeIndex(props)
    }

    @Synchronized
    fun remove(id: String) {
        val props = readIndex()
        require(props.getProperty("patch.$id.name") != null) { "Patch not found." }
        val dir = File(root, id)
        require(dir.canonicalFile.parentFile == root.canonicalFile) { "Unsafe patch path." }
        check(dir.deleteRecursively()) { "Could not remove patch files." }
        props.stringPropertyNames().filter { it.startsWith("patch.$id.") }.forEach(props::remove)
        writeIndex(props)
    }

    /**
     * Builds a merged DpFileList from enabled patches.
     * Earlier library entries have higher precedence when CPK names collide.
     * A patch without its own DpFileList is retained in the library but is not
     * eligible for activation until a compatible list is supplied.
     */
    @Synchronized
    fun buildMergedDpFileList(maxCpks: Int = 64): ByteArray {
        val enabled = snapshot().patches.filter { it.enabled }
        val merged = LinkedHashMap<String, Record>()
        enabled.forEach { patch ->
            require(patch.hasDpFileList) { "${patch.name}: DpFileList.bin is missing." }
            val records = readRecords(File(patch.directory, "DpFileList.bin"))
            val patchNames = patch.cpks.map { it.lowercase() }.toSet()
            records.forEach { record ->
                require(record.name.lowercase() in patchNames) {
                    "${patch.name}: ${record.name} is listed but the CPK is missing."
                }
                merged.putIfAbsent(record.name.lowercase(), record)
            }
        }
        require(merged.isNotEmpty()) { "No active CPK entries found." }
        require(merged.size <= maxCpks) { "At most $maxCpks CPK files can be active." }
        return writeRecords(merged.values.toList())
    }

    private data class Record(val name: String, val priority: Int, val unknown0: Int, val unknown1: Int)

    private fun readRecords(file: File): List<Record> {
        val bytes = file.readBytes()
        require(bytes.size >= RECORD_SIZE) { "DpFileList.bin is shorter than one record." }
        val out = ArrayList<Record>()
        var offset = 0
        while (offset + RECORD_SIZE <= bytes.size) {
            val b = ByteBuffer.wrap(bytes, offset, RECORD_SIZE).order(ByteOrder.BIG_ENDIAN)
            val magic = b.int.toLong() and 0xffffffffL
            val priority = b.int
            val u0 = b.int
            val u1 = b.int
            if (magic == 0L && priority == 0 && u0 == 0 && u1 == 0) break
            require(magic == MAGIC.toLong() && u0 == 100 && u1 == 101) { "Invalid DpFileList record at index ${out.size}." }
            val nameBytes = ByteArray(32); b.get(nameBytes)
            val name = nameBytes.toString(Charsets.ISO_8859_1).substringBefore('\u0000')
            require(name.isNotBlank() && name.endsWith(".cpk", true) && !name.contains('/') && !name.contains('\\')) {
                "Unsafe CPK name in DpFileList: $name"
            }
            out += Record(name, priority, u0, u1)
            offset += RECORD_SIZE
        }
        require(out.isNotEmpty()) { "DpFileList.bin has no CPK records." }
        return out
    }

    private fun validatePatchDpFileList(file: File, cpks: List<String>) {
        val names = readRecords(file).map { it.name.lowercase() }.toSet()
        val actual = cpks.map { it.lowercase() }.toSet()
        require(names.all { it in actual }) { "DpFileList.bin refers to a CPK missing from this patch." }
    }

    private fun writeRecords(records: List<Record>): ByteArray {
        val output = ByteBuffer.allocate(records.size * RECORD_SIZE).order(ByteOrder.BIG_ENDIAN)
        records.forEachIndexed { i, record ->
            output.putInt(MAGIC.toInt())
            output.putInt(i)
            output.putInt(100)
            output.putInt(101)
            val name = record.name.toByteArray(Charsets.ISO_8859_1)
            require(name.size in 1..31) { "CPK filename is too long: ${record.name}" }
            output.put(name)
            repeat(32 - name.size) { output.put(0) }
        }
        return output.array()
    }

    private fun findConflicts(patches: List<Patch>): List<Conflict> =
        patches.flatMap { patch -> patch.cpks.map { it.lowercase() to patch.name } }
            .groupBy({ it.first }, { it.second })
            .filterValues { it.size > 1 }
            .map { (name, owners) -> Conflict(name, owners.first(), owners.drop(1)) }

    private fun readIndex(): Properties = Properties().apply {
        if (index.isFile) FileInputStream(index).use(::load)
    }

    private fun writeIndex(props: Properties) {
        val temp = File(root, "library.properties.tmp")
        FileOutputStream(temp).use { props.store(it, "KOX Patch Library") }
        check(temp.renameTo(index)) { "Could not save patch library index." }
    }

    companion object {
        private const val RECORD_SIZE = 48
        private const val MAGIC = 0x262L
    }
}
