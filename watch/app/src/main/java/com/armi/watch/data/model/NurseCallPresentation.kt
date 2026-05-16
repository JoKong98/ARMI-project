package com.armi.watch.data.model

import java.time.Duration
import java.time.OffsetDateTime
import java.time.format.DateTimeFormatter

const val STATUS_PENDING = "PENDING"
const val STATUS_IN_PROGRESS = "IN_PROGRESS"
const val STATUS_RESOLVED = "RESOLVED"
const val STATUS_CANCELED = "CANCELED"

const val PRIORITY_NORMAL = "NORMAL"
const val PRIORITY_HIGH = "HIGH"
const val PRIORITY_EMERGENCY = "EMERGENCY"

fun sortNurseCalls(items: List<NurseCallItem>): List<NurseCallItem> {
    return items.sortedWith(
        compareBy<NurseCallItem> { it.priorityRank() }
            .thenByDescending { parseCreatedAt(it.createdAt)?.toInstant() },
    )
}

fun NurseCallItem.priorityLabel(): String {
    return when (priority) {
        PRIORITY_EMERGENCY -> "\uD83D\uDEA8 긴급 호출"
        PRIORITY_HIGH -> "\u26A0\uFE0F 중요 호출"
        else -> "\uD83D\uDD14 일반 호출"
    }
}

fun NurseCallItem.priorityShortLabel(): String {
    return when (priority) {
        PRIORITY_EMERGENCY -> "\uD83D\uDEA8 긴급"
        PRIORITY_HIGH -> "\u26A0\uFE0F 중요"
        else -> "\uD83D\uDD14 일반"
    }
}

fun NurseCallItem.locationLabel(): String {
    val room = roomCode?.takeIf { it.isNotBlank() }
    val bed = bedNumber?.takeIf { it.isNotBlank() }
    return if (room == null || bed == null) {
        "위치 미배정"
    } else {
        "${room}호 ${bed}침상"
    }
}

fun String.statusLabel(): String {
    return when (this) {
        STATUS_PENDING -> "대기중"
        STATUS_IN_PROGRESS -> "가는중"
        STATUS_RESOLVED -> "완료됨"
        STATUS_CANCELED -> "취소됨"
        else -> this
    }
}

fun formatCreatedAtForList(createdAt: String): String {
    val value = parseCreatedAt(createdAt) ?: return "--:--"
    val duration = Duration.between(value.toInstant(), OffsetDateTime.now().toInstant())
    val minutes = duration.toMinutes()
    return when {
        minutes < 1 -> "방금 전"
        minutes in 1..59 -> "${minutes}분 전"
        else -> value.format(TIME_FORMATTER)
    }
}

fun formatCreatedAtForDetail(createdAt: String): String {
    return parseCreatedAt(createdAt)?.format(TIME_FORMATTER) ?: "--:--"
}

fun refreshIntervalLabel(status: String): String {
    return if (status == STATUS_IN_PROGRESS) {
        "10초마다 자동 갱신"
    } else {
        "5초마다 자동 갱신"
    }
}

private fun NurseCallItem.priorityRank(): Int {
    return when (priority) {
        PRIORITY_EMERGENCY -> 0
        PRIORITY_HIGH -> 1
        else -> 2
    }
}

private fun parseCreatedAt(value: String): OffsetDateTime? {
    return runCatching { OffsetDateTime.parse(value) }.getOrNull()
}

private val TIME_FORMATTER: DateTimeFormatter = DateTimeFormatter.ofPattern("HH:mm")
