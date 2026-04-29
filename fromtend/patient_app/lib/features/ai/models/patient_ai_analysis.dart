class PatientAiAnalysis {
  const PatientAiAnalysis({
    required this.normalizedUserText,
    required this.replyText,
    required this.intent,
    required this.targetCode,
    required this.targetLabel,
    required this.needsMission,
    required this.isInquiry,
    required this.stepLabels,
    required this.progressMessage,
    this.modelName,
  });

  final String normalizedUserText;
  final String replyText;
  final String intent;
  final String targetCode;
  final String? targetLabel;
  final bool needsMission;
  final bool isInquiry;
  final List<String> stepLabels;
  final String progressMessage;
  final String? modelName;

  factory PatientAiAnalysis.fromJson(
    Map<String, dynamic> json, {
    String? modelName,
  }) {
    final stepLabels = (json['stepLabels'] as List<dynamic>? ?? const [])
        .whereType<String>()
        .where((item) => item.trim().isNotEmpty)
        .toList();

    return PatientAiAnalysis(
      normalizedUserText:
          (json['normalizedUserText'] as String? ?? '').trim(),
      replyText: (json['replyText'] as String? ?? '').trim(),
      intent: (json['intent'] as String? ?? 'SMALL_TALK').trim(),
      targetCode: (json['targetCode'] as String? ?? 'NONE').trim(),
      targetLabel: (json['targetLabel'] as String?)?.trim(),
      needsMission: json['needsMission'] == true,
      isInquiry: json['isInquiry'] == true,
      stepLabels: stepLabels,
      progressMessage:
          (json['progressMessage'] as String? ?? '').trim(),
      modelName: modelName,
    );
  }

  PatientAiAnalysis normalized() {
    return PatientAiAnalysis(
      normalizedUserText: normalizedUserText.isEmpty
          ? '요청 내용을 다시 말씀해 주세요.'
          : normalizedUserText,
      replyText: replyText.isEmpty ? '말씀하신 내용을 확인했어요.' : replyText,
      intent: intent.isEmpty ? 'SMALL_TALK' : intent,
      targetCode: targetCode.isEmpty ? 'NONE' : targetCode,
      targetLabel: (targetLabel?.isEmpty ?? true) ? null : targetLabel,
      needsMission: needsMission,
      isInquiry: isInquiry,
      stepLabels: stepLabels,
      progressMessage: progressMessage,
      modelName: modelName,
    );
  }
}
