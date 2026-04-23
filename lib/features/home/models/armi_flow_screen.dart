enum ArmiFlowScreen {
  home,
  listening,
  progress,
  medicalNote,
  emotionPreview,
  emergency,
}

extension ArmiFlowScreenX on ArmiFlowScreen {
  String get label {
    switch (this) {
      case ArmiFlowScreen.home:
        return '홈';
      case ArmiFlowScreen.listening:
        return '듣는 중';
      case ArmiFlowScreen.progress:
        return '진행 중';
      case ArmiFlowScreen.medicalNote:
        return '의료 전달';
      case ArmiFlowScreen.emotionPreview:
        return '감정 프리뷰';
      case ArmiFlowScreen.emergency:
        return '긴급 호출';
    }
  }
}
