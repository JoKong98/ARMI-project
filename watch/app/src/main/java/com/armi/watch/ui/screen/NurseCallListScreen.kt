package com.armi.watch.ui.screen

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.rememberScalingLazyListState
import androidx.wear.compose.material.Button
import androidx.wear.compose.material.ButtonDefaults
import androidx.wear.compose.material.Card
import androidx.wear.compose.material.CardDefaults
import androidx.wear.compose.material.CircularProgressIndicator
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.PositionIndicator
import androidx.wear.compose.material.Scaffold
import androidx.wear.compose.material.Text
import androidx.wear.compose.material.TimeText
import androidx.wear.compose.material.Vignette
import androidx.wear.compose.material.VignettePosition
import com.armi.watch.NurseCallUiState
import com.armi.watch.data.model.NurseCallItem
import com.armi.watch.data.model.PRIORITY_EMERGENCY
import com.armi.watch.data.model.PRIORITY_HIGH
import com.armi.watch.data.model.STATUS_IN_PROGRESS
import com.armi.watch.data.model.STATUS_PENDING
import com.armi.watch.data.model.formatCreatedAtForList
import com.armi.watch.data.model.locationLabel
import com.armi.watch.data.model.priorityShortLabel
import com.armi.watch.data.model.statusLabel
import com.armi.watch.ui.theme.LocalArmiWatchPalette

@Composable
fun NurseCallListScreen(
    uiState: NurseCallUiState,
    onSelectStatus: (String) -> Unit,
    onCallClick: (NurseCallItem) -> Unit,
) {
    val listState = rememberScalingLazyListState()
    val palette = LocalArmiWatchPalette.current

    Scaffold(
        modifier = Modifier
            .fillMaxSize()
            .background(palette.background),
        timeText = {
            TimeText(
                timeTextStyle = MaterialTheme.typography.caption1.copy(
                    color = palette.secondaryText,
                ),
            )
        },
        vignette = { Vignette(vignettePosition = VignettePosition.TopAndBottom) },
        positionIndicator = { PositionIndicator(scalingLazyListState = listState) },
    ) {
        ScalingLazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .background(palette.background)
                .padding(horizontal = 12.dp),
            state = listState,
            contentPadding = PaddingValues(top = 24.dp, bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            item {
                Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
                    Text(
                        text = "ARMI 호출",
                        fontSize = 18.sp,
                        fontWeight = FontWeight.Bold,
                        color = palette.primaryText,
                    )
                    Text(
                        text = "대기 ${uiState.summary?.pending ?: 0} · 처리중 ${uiState.summary?.inProgress ?: 0}",
                        fontSize = 13.sp,
                        color = palette.secondaryText,
                    )
                }
            }

            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    StatusButton(
                        text = "대기",
                        selected = uiState.selectedStatus == STATUS_PENDING,
                        onClick = { onSelectStatus(STATUS_PENDING) },
                        modifier = Modifier.weight(1f),
                    )
                    StatusButton(
                        text = "처리중",
                        selected = uiState.selectedStatus == STATUS_IN_PROGRESS,
                        onClick = { onSelectStatus(STATUS_IN_PROGRESS) },
                        modifier = Modifier.weight(1f),
                    )
                }
            }

            if (uiState.isLoading && uiState.calls.isEmpty()) {
                item {
                    Box(
                        modifier = Modifier.fillMaxWidth(),
                        contentAlignment = Alignment.Center,
                    ) {
                        CircularProgressIndicator(
                            indicatorColor = palette.primaryAction,
                        )
                    }
                }
                item {
                    Text(
                        text = "호출을 불러오는 중...",
                        fontSize = 14.sp,
                        color = palette.secondaryText,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            } else if (uiState.errorMessage != null && uiState.calls.isEmpty()) {
                item {
                    Card(
                        onClick = {},
                        backgroundPainter = CardDefaults.cardBackgroundPainter(
                            startBackgroundColor = palette.emergencySurface,
                            endBackgroundColor = palette.emergencySurface,
                        ),
                    ) {
                        Text(
                            text = uiState.errorMessage,
                            color = palette.emergencyText,
                            fontSize = 13.sp,
                        )
                    }
                }
            } else if (uiState.calls.isEmpty()) {
                item {
                    Card(
                        onClick = {},
                        backgroundPainter = CardDefaults.cardBackgroundPainter(
                            startBackgroundColor = palette.surface,
                            endBackgroundColor = palette.surface,
                        ),
                    ) {
                        Text(
                            text = "현재 호출 없음",
                            fontSize = 15.sp,
                            color = palette.secondaryText,
                            textAlign = TextAlign.Center,
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                }
            } else {
                items(uiState.calls.size) { index ->
                    NurseCallCard(
                        item = uiState.calls[index],
                        onClick = { onCallClick(uiState.calls[index]) },
                    )
                }
            }
        }
    }
}

@Composable
private fun StatusButton(
    text: String,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val palette = LocalArmiWatchPalette.current

    Button(
        modifier = modifier.height(44.dp),
        onClick = onClick,
        shape = RoundedCornerShape(18.dp),
        colors = if (selected) {
            ButtonDefaults.primaryButtonColors(
                backgroundColor = palette.primaryAction,
                contentColor = palette.primaryActionText,
            )
        } else {
            ButtonDefaults.secondaryButtonColors(
                backgroundColor = palette.surface,
                contentColor = palette.primaryText,
            )
        },
    ) {
        Text(
            text = text,
            fontSize = 13.sp,
            fontWeight = FontWeight.SemiBold,
        )
    }
}

@Composable
private fun NurseCallCard(
    item: NurseCallItem,
    onClick: () -> Unit,
) {
    val palette = LocalArmiWatchPalette.current
    val (startColor, endColor, badgeColor) = when (item.priority) {
        PRIORITY_EMERGENCY -> Triple(palette.emergencySurface, palette.emergencySurface, palette.emergencyText)
        PRIORITY_HIGH -> Triple(palette.highSurface, palette.highSurface, palette.highText)
        else -> Triple(palette.normalSurface, palette.normalSurface, palette.primaryAction)
    }

    Card(
        onClick = onClick,
        backgroundPainter = CardDefaults.cardBackgroundPainter(
            startBackgroundColor = startColor,
            endBackgroundColor = endColor,
        ),
    ) {
        Column(
            verticalArrangement = Arrangement.spacedBy(4.dp),
            modifier = Modifier.padding(vertical = 2.dp),
        ) {
            Text(
                text = item.priorityShortLabel(),
                fontSize = 12.sp,
                fontWeight = FontWeight.Bold,
                color = badgeColor,
            )
            Text(
                text = item.locationLabel(),
                fontSize = 17.sp,
                fontWeight = FontWeight.ExtraBold,
                color = palette.primaryText,
            )
            Text(
                text = "${item.patientName} 환자",
                fontSize = 14.sp,
                fontWeight = FontWeight.SemiBold,
                color = palette.primaryText,
            )
            item.requestText?.takeIf { it.isNotBlank() }?.let { requestText ->
                Text(
                    text = "요청: $requestText",
                    fontSize = 12.sp,
                    color = palette.secondaryText,
                )
            }
            Text(
                text = "${formatCreatedAtForList(item.createdAt)} · ${item.nurseCallStatus.statusLabel()}",
                fontSize = 12.sp,
                color = palette.secondaryText,
            )
        }
    }
}
