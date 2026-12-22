package com.pes2017.recomp

import android.content.Context
import android.net.Uri
import android.provider.DocumentsContract
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import java.security.MessageDigest

/**
 * VM-style private patch inbox. Imported sources are retained under
 * files/patch/imports so the scanner/service can reopen them after the picker
 * activity is gone. Installed game data remains owned by PatchInstaller.
 */
internal object KoxPatchLibrary {
    private const val MAX_DEPTH = 32
    private const val MAX_FILES = 20000

    private fun root(context: Context): File =
        File(context.filesDir, "patch/imports").apply { mkdirs() }

    fun stageDocument(context: Context, uri: Uri, displayName: String): File {
        val targetRoot = root(context)
        val safe = safeName(displayName)
        val target = File(targetRoot, "${stableId(uri.toString())}-$safe")
        if (target.isFile && target.length() > 0L) return target
        val temp = File(targetRoot, target.name + ".partial")
        try {
            context.contentResolver.openInputStream(uri)?.use { input ->
                FileOutputStream(temp).use { output -> input.copyTo(output) }
            } ?: throw IOException("Cannot open selected patch document")
            if (!temp.isFile || temp.length() <= 0L) throw IOException("Imported patch is empty")
            if (!temp.renameTo(target)) throw IOException("Cannot finalize imported patch")
            return target
        } finally {
            temp.delete()
        }
    }

    fun stageTree(context: Context, tree: Uri, displayName: String): File {
        val targetRoot = root(context)
        val target = File(targetRoot, "${stableId(tree.toString())}-${safeName(displayName)}")
        if (target.isDirectory && (target.list()?.isNotEmpty() == true)) return target
        val temp = File(targetRoot, target.name + ".partial")
        deleteTree(temp)
        if (!temp.mkdirs()) throw IOException("Cannot create patch staging folder")
        var count = 0
        try {
            val treeId = DocumentsContract.getTreeDocumentId(tree)
            val rootUri = DocumentsContract.buildDocumentUriUsingTree(tree, treeId)
            copyDocumentTree(context, tree, rootUri, temp, 0) { count++; if (count > MAX_FILES) throw IOException("Patch contains too many files") }
            if (temp.list()?.isEmpty() != false) throw IOException("Selected patch folder is empty")
            deleteTree(target)
            if (!temp.renameTo(target)) throw IOException("Cannot finalize patch folder")
            return target
        } catch (error: Throwable) {
            deleteTree(temp)
            throw error
        }
    }

    private fun copyDocumentTree(
        context: Context,
        tree: Uri,
        directoryUri: Uri,
        destination: File,
        depth: Int,
        onFile: () -> Unit,
    ) {
        if (depth > MAX_DEPTH) throw IOException("Patch folder nesting is too deep")
        val documentId = DocumentsContract.getDocumentId(directoryUri)
        val childrenUri = DocumentsContract.buildChildDocumentsUriUsingTree(tree, documentId)
        val projection = arrayOf(
            DocumentsContract.Document.COLUMN_DOCUMENT_ID,
            DocumentsContract.Document.COLUMN_DISPLAY_NAME,
            DocumentsContract.Document.COLUMN_MIME_TYPE,
        )
        context.contentResolver.query(childrenUri, projection, null, null, null)?.use { cursor ->
            val idCol = cursor.getColumnIndexOrThrow(DocumentsContract.Document.COLUMN_DOCUMENT_ID)
            val nameCol = cursor.getColumnIndexOrThrow(DocumentsContract.Document.COLUMN_DISPLAY_NAME)
            val mimeCol = cursor.getColumnIndexOrThrow(DocumentsContract.Document.COLUMN_MIME_TYPE)
            while (cursor.moveToNext()) {
                val id = cursor.getString(idCol)
                val name = safeName(cursor.getString(nameCol) ?: "unnamed")
                val mime = cursor.getString(mimeCol)
                val childUri = DocumentsContract.buildDocumentUriUsingTree(tree, id)
                val output = File(destination, name)
                if (!output.canonicalPath.startsWith(destination.canonicalPath + File.separator)) {
                    throw IOException("Unsafe path in selected patch folder")
                }
                if (mime == DocumentsContract.Document.MIME_TYPE_DIR) {
                    if (!output.mkdirs() && !output.isDirectory) throw IOException("Cannot create $name")
                    copyDocumentTree(context, tree, childUri, output, depth + 1, onFile)
                } else {
                    onFile()
                    context.contentResolver.openInputStream(childUri)?.use { input ->
                        FileOutputStream(output).use { sink -> input.copyTo(sink) }
                    } ?: throw IOException("Cannot read $name")
                }
            }
        } ?: throw IOException("Cannot read selected patch folder")
    }

    fun stageDocuments(context: Context, documents: List<Pair<Uri, String>>): File {
        if (documents.isEmpty()) throw IOException("No patch files selected")
        if (documents.size > MAX_FILES) throw IOException("Too many patch files selected")
        val targetRoot = root(context)
        val batchName = "direct-" + System.currentTimeMillis().toString()
        val target = File(targetRoot, batchName)
        val temp = File(targetRoot, "$batchName.partial")
        deleteTree(temp)
        if (!temp.mkdirs()) throw IOException("Cannot create direct patch staging folder")
        try {
            val seen = HashSet<String>()
            documents.forEach { (uri, displayName) ->
                val name = safeName(displayName)
                if (!seen.add(name.lowercase(java.util.Locale.ROOT))) {
                    throw IOException("Duplicate selected filename: $name")
                }
                val output = File(temp, name)
                context.contentResolver.openInputStream(uri)?.use { input ->
                    FileOutputStream(output).use { sink -> input.copyTo(sink) }
                } ?: throw IOException("Cannot read selected patch file: $name")
                if (!output.isFile || output.length() <= 0L) {
                    throw IOException("Selected patch file is empty: $name")
                }
            }
            if (!temp.renameTo(target)) throw IOException("Cannot finalize direct patch staging")
            return target
        } catch (error: Throwable) {
            deleteTree(temp)
            throw error
        }
    }

    fun deleteImport(context: Context, name: String): Boolean {
        val base = root(context).canonicalFile
        val target = File(base, name).canonicalFile
        if (target.parentFile != base) return false
        return deleteTree(target)
    }

    fun imports(context: Context): List<File> =
        root(context).listFiles()?.filter { it.name.endsWith(".partial").not() }?.sortedByDescending { it.lastModified() } ?: emptyList()

    private fun safeName(value: String): String {
        val cleaned = value.substringAfterLast('/').substringAfterLast('\\')
            .replace(Regex("[^A-Za-z0-9._-]"), "_")
            .trim('.')
            .take(100)
        return cleaned.ifBlank { "patch-import" }
    }

    private fun stableId(value: String): String =
        MessageDigest.getInstance("SHA-256").digest(value.toByteArray(Charsets.UTF_8))
            .take(8).joinToString("") { "%02x".format(it) }

    private fun deleteTree(file: File): Boolean {
        if (file.isDirectory) file.listFiles()?.forEach { deleteTree(it) }
        return !file.exists() || file.delete()
    }
}
