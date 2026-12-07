package org.nextcolor.nfcdongle

import android.app.Activity
import android.nfc.NfcAdapter
import android.os.Bundle
import android.text.method.PasswordTransformationMethod
import android.view.View
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.RadioGroup
import android.widget.TextView
import android.widget.Toast
import org.nextcolor.nfcdongle.nfc.PayloadStore
import java.security.GeneralSecurityException

class MainActivity : Activity() {
    private lateinit var messageField: EditText
    private lateinit var statusText: TextView
    private lateinit var autoSubmit: CheckBox
    private lateinit var readyButton: Button
    private lateinit var cancelButton: Button
    private lateinit var protocol: RadioGroup
    private lateinit var instruction: RadioGroup
    private lateinit var keyFields: View
    private lateinit var messageFields: View
    private lateinit var encryptionKey: EditText
    private lateinit var authenticationKey: EditText

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        messageField = findViewById(R.id.messageField)
        statusText = findViewById(R.id.statusText)
        autoSubmit = findViewById(R.id.autoSubmit)
        readyButton = findViewById(R.id.readyButton)
        cancelButton = findViewById(R.id.cancelButton)
        protocol = findViewById(R.id.protocol)
        instruction = findViewById(R.id.instruction)
        keyFields = findViewById(R.id.keyFields)
        messageFields = findViewById(R.id.messageFields)
        encryptionKey = findViewById(R.id.encryptionKey)
        authenticationKey = findViewById(R.id.authenticationKey)
        findViewById<CheckBox>(R.id.showKeys).setOnCheckedChangeListener { _, show ->
            for (field in listOf(encryptionKey, authenticationKey)) {
                val start = field.selectionStart
                val end = field.selectionEnd
                field.transformationMethod = if (show) null else PasswordTransformationMethod.getInstance()
                if (start >= 0 && end >= 0) field.setSelection(start, end)
            }
        }

        PayloadStore.onConsumed = { runOnUiThread { onPayloadDelivered() } }

        protocol.setOnCheckedChangeListener { _, _ -> updateFields() }
        instruction.setOnCheckedChangeListener { _, _ -> updateFields() }
        readyButton.setOnClickListener { armRequest() }
        cancelButton.setOnClickListener { disarmMessage() }

        updateFields()
        updateUi()
    }

    override fun onResume() {
        super.onResume()
        PayloadStore.isAppInForeground = true
    }

    override fun onPause() {
        PayloadStore.isAppInForeground = false
        super.onPause()
    }

    override fun onDestroy() {
        PayloadStore.onConsumed = null
        super.onDestroy()
    }

    private fun updateFields() {
        keyFields.visibility = if (usesSecureProtocol()) View.VISIBLE else View.GONE
        messageFields.visibility =
            if (instruction.checkedRadioButtonId == R.id.typeMessage) View.VISIBLE else View.GONE
    }

    private fun usesSecureProtocol() = protocol.checkedRadioButtonId == R.id.secureProtocol

    private fun armRequest() {
        if (NfcAdapter.getDefaultAdapter(this)?.isEnabled != true) {
            toast(R.string.error_nfc)
            return
        }
        val action = when (instruction.checkedRadioButtonId) {
            R.id.unlock -> Protocol.INSTRUCTION_UNLOCK
            R.id.lock -> Protocol.INSTRUCTION_LOCK
            else -> Protocol.INSTRUCTION_MESSAGE
        }
        val message = if (action == Protocol.INSTRUCTION_MESSAGE) {
            val resolved = Message.resolveEditorText(messageField.text.toString(), autoSubmit.isChecked)
            if (resolved.isEmpty()) {
                toast(R.string.error_empty)
                return
            }
            Message.toUtf8Payload(resolved)
        } else {
            byteArrayOf()
        }
        val maxBytes = if (usesSecureProtocol()) Protocol.MAX_SECURE_MESSAGE_BYTES else Protocol.MAX_MESSAGE_BYTES
        if (message.size > maxBytes) {
            toast(getString(R.string.error_too_long, maxBytes))
            return
        }
        val payload = if (usesSecureProtocol()) {
            encodeSecureRequest(action, message) ?: return
        } else {
            Protocol.encodePlainRequest(action, message)
        }
        PayloadStore.arm(payload)
        updateUi()
    }

    private fun encodeSecureRequest(action: Byte, message: ByteArray): ByteArray? {
        val encryption = Protocol.decodeKey(encryptionKey.text.toString())
        val authentication = Protocol.decodeKey(authenticationKey.text.toString())
        if (encryption == null) encryptionKey.error = getString(R.string.error_key)
        if (authentication == null) authenticationKey.error = getString(R.string.error_key)
        if (encryption == null || authentication == null) return null

        val preferences = getPreferences(MODE_PRIVATE)
        val counter = maxOf(System.currentTimeMillis(), preferences.getLong("lastCounter", 0) + 1)
        val payload = try {
            Protocol.encodeSecureRequest(action, message, counter, encryption, authentication)
        } catch (_: GeneralSecurityException) {
            toast(R.string.error_secure_request)
            return null
        }
        if (!preferences.edit().putLong("lastCounter", counter).commit()) {
            toast(R.string.error_secure_request)
            return null
        }
        return payload
    }

    private fun disarmMessage() {
        PayloadStore.disarm()
        updateUi()
    }

    private fun onPayloadDelivered() {
        updateUi()
        statusText.setText(R.string.status_tapped)
    }

    private fun updateUi() {
        val armed = PayloadStore.isArmed()
        statusText.setText(if (armed) R.string.status_armed else R.string.status_idle)
        readyButton.isEnabled = !armed
        cancelButton.isEnabled = armed
        messageField.isEnabled = !armed
        autoSubmit.isEnabled = !armed
        encryptionKey.isEnabled = !armed
        authenticationKey.isEnabled = !armed
        for (group in listOf(protocol, instruction)) {
            for (index in 0 until group.childCount) group.getChildAt(index).isEnabled = !armed
        }
    }

    private fun toast(text: String) {
        Toast.makeText(this, text, Toast.LENGTH_SHORT).show()
    }

    private fun toast(resId: Int) {
        Toast.makeText(this, resId, Toast.LENGTH_SHORT).show()
    }
}
