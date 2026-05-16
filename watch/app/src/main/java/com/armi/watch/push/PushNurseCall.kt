package com.armi.watch.push

import android.content.Intent
import com.armi.watch.data.model.NurseCallItem
import com.armi.watch.data.model.PRIORITY_NORMAL
import com.armi.watch.data.model.STATUS_PENDING
import java.time.OffsetDateTime

data class PushNurseCall(
    val nurseCallId: Long,
    val priority: String,
    val patientName: String,
    val roomCode: String?,
    val bedNumber: String?,
    val requestText: String?,
    val createdAt: String,
) {
    fun toNurseCallItem(): NurseCallItem {
        return NurseCallItem(
            nurseCallId = nurseCallId,
            missionId = null,
            patientId = 0L,
            patientName = patientName,
            patientAge = null,
            patientSex = null,
            bedStationId = null,
            roomCode = roomCode,
            bedNumber = bedNumber,
            requestText = requestText,
            priority = priority.ifBlank { PRIORITY_NORMAL },
            nurseCallStatus = STATUS_PENDING,
            createdAt = createdAt.ifBlank { OffsetDateTime.now().toString() },
            resolvedAt = null,
        )
    }

    fun putExtras(intent: Intent): Intent {
        return intent.apply {
            putExtra(EXTRA_NURSE_CALL_ID, nurseCallId)
            putExtra(EXTRA_PRIORITY, priority)
            putExtra(EXTRA_PATIENT_NAME, patientName)
            putExtra(EXTRA_ROOM_CODE, roomCode)
            putExtra(EXTRA_BED_NUMBER, bedNumber)
            putExtra(EXTRA_REQUEST_TEXT, requestText)
            putExtra(EXTRA_CREATED_AT, createdAt)
        }
    }

    companion object {
        const val TYPE_NURSE_CALL = "NURSE_CALL"

        private const val EXTRA_NURSE_CALL_ID = "nurseCallId"
        private const val EXTRA_PRIORITY = "priority"
        private const val EXTRA_PATIENT_NAME = "patientName"
        private const val EXTRA_ROOM_CODE = "roomCode"
        private const val EXTRA_BED_NUMBER = "bedNumber"
        private const val EXTRA_REQUEST_TEXT = "requestText"
        private const val EXTRA_CREATED_AT = "createdAt"

        fun fromRemoteData(data: Map<String, String>): PushNurseCall? {
            if (data["type"] != TYPE_NURSE_CALL) {
                return null
            }

            val nurseCallId = data[EXTRA_NURSE_CALL_ID]?.toLongOrNull() ?: return null
            return PushNurseCall(
                nurseCallId = nurseCallId,
                priority = data[EXTRA_PRIORITY].orEmpty(),
                patientName = data[EXTRA_PATIENT_NAME].orEmpty().ifBlank { "환자" },
                roomCode = data[EXTRA_ROOM_CODE],
                bedNumber = data[EXTRA_BED_NUMBER],
                requestText = data[EXTRA_REQUEST_TEXT],
                createdAt = data[EXTRA_CREATED_AT].orEmpty(),
            )
        }

        fun fromIntent(intent: Intent?): PushNurseCall? {
            intent ?: return null
            val nurseCallId = intent.getLongExtra(EXTRA_NURSE_CALL_ID, -1L)
            if (nurseCallId <= 0L) {
                return null
            }

            return PushNurseCall(
                nurseCallId = nurseCallId,
                priority = intent.getStringExtra(EXTRA_PRIORITY).orEmpty(),
                patientName = intent.getStringExtra(EXTRA_PATIENT_NAME).orEmpty().ifBlank { "환자" },
                roomCode = intent.getStringExtra(EXTRA_ROOM_CODE),
                bedNumber = intent.getStringExtra(EXTRA_BED_NUMBER),
                requestText = intent.getStringExtra(EXTRA_REQUEST_TEXT),
                createdAt = intent.getStringExtra(EXTRA_CREATED_AT).orEmpty(),
            )
        }
    }
}
