package org.nextcolor.nfcdongle

import java.nio.charset.StandardCharsets

/**
 * builds UTF-8 text for the dongle
 * includes some functionality like \n to newline byte with double backslash escapes
 */
object Message {
    /**
     * newline encoder:
     * - preserves line breaks via keyboard
     * - `\n` (backslash + n) is turned into newline byte
     * - `\\n` (backslash + backslash + n) splits into the actual `\` and `n` bytes
     * - `\\` turns into just `\` for any other character
     */
    fun resolveEditorText(raw: String, autoSubmit: Boolean): String {
        val decoded = decodeEscapes(raw)
        return if (autoSubmit && !decoded.endsWith("\n")) decoded + "\n" else decoded
    }

    fun toUtf8Payload(text: String): ByteArray =
        text.toByteArray(StandardCharsets.UTF_8)

    fun decodeEscapes(raw: String): String {
        val out = StringBuilder(raw.length)
        var i = 0
        while (i < raw.length) {
            if (raw[i] != '\\' || i + 1 >= raw.length) {
                out.append(raw[i])
                i++
                continue
            }
            when (raw[i + 1]) {
                'n' -> {
                    out.append('\n')
                    i += 2
                }
                '\\' -> {
                    if (i + 2 < raw.length && raw[i + 2] == 'n') {
                        out.append('\\')
                        out.append('n')
                        i += 3
                    } else {
                        out.append('\\')
                        i += 2
                    }
                }
                else -> {
                    out.append(raw[i])
                    i++
                }
            }
        }
        return out.toString()
    }
}