import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';

enum QuickRequest {
  water,
  phone,
  tissue,
  toilet,
  directInput,
}

extension QuickRequestX on QuickRequest {
  String get label {
    switch (this) {
      case QuickRequest.water:
        return '물';
      case QuickRequest.phone:
        return '휴대폰';
      case QuickRequest.tissue:
        return '티슈';
      case QuickRequest.toilet:
        return '화장실';
      case QuickRequest.directInput:
        return '직접 입력';
    }
  }

  String get apiCode {
    switch (this) {
      case QuickRequest.water:
        return 'WATER';
      case QuickRequest.phone:
        return 'PHONE';
      case QuickRequest.tissue:
        return 'TISSUE';
      case QuickRequest.toilet:
        return 'TOILET';
      case QuickRequest.directInput:
        return 'TEXT';
    }
  }

  IconData get icon {
    switch (this) {
      case QuickRequest.water:
        return Icons.water_drop_rounded;
      case QuickRequest.phone:
        return Icons.smartphone_rounded;
      case QuickRequest.tissue:
        return Icons.inventory_2_rounded;
      case QuickRequest.toilet:
        return Icons.wc_rounded;
      case QuickRequest.directInput:
        return Icons.keyboard_alt_rounded;
    }
  }

  String get homePrompt {
    switch (this) {
      case QuickRequest.water:
        return '물 좀 가져다줘';
      case QuickRequest.phone:
        return '휴대폰 가져다줘';
      case QuickRequest.tissue:
        return '티슈 가져다줘';
      case QuickRequest.toilet:
        return '화장실 가고 싶어요';
      case QuickRequest.directInput:
        return '직접 입력하기';
    }
  }

  String get utterance {
    switch (this) {
      case QuickRequest.water:
        return '물 좀 가져다줘';
      case QuickRequest.phone:
        return '핸드폰 좀 가져다줘';
      case QuickRequest.tissue:
        return '휴지 좀 가져다줘';
      case QuickRequest.toilet:
        return '화장실 가고 싶어요. 도와주세요';
      case QuickRequest.directInput:
        return '';
    }
  }

  String get progressHeadline {
    switch (this) {
      case QuickRequest.water:
        return '물을\n준비하고 있어요';
      case QuickRequest.phone:
        return '휴대폰을\n찾고 있어요';
      case QuickRequest.tissue:
        return '티슈를\n준비하고 있어요';
      case QuickRequest.toilet:
        return '화장실 이동을\n도와드릴게요';
      case QuickRequest.directInput:
        return '요청 내용을\n전달하고 있어요';
    }
  }

  /// 확인 패널 대제목 (예: "물 요청", "요청 내용 입력")
  String get confirmTitle {
    switch (this) {
      case QuickRequest.water:
        return '물 요청';
      case QuickRequest.phone:
        return '휴대폰 요청';
      case QuickRequest.tissue:
        return '티슈 요청';
      case QuickRequest.toilet:
        return '화장실 요청';
      case QuickRequest.directInput:
        return '요청 내용 입력';
    }
  }

  /// 확인 패널 보조 질문 문장
  String get confirmHeadline {
    switch (this) {
      case QuickRequest.water:
        return '물을 가져다 드릴까요?';
      case QuickRequest.phone:
        return '휴대폰을 가져다 드릴까요?';
      case QuickRequest.tissue:
        return '티슈를 가져다 드릴까요?';
      case QuickRequest.toilet:
        return '화장실 이동을 도와드릴까요?';
      case QuickRequest.directInput:
        return '필요한 내용을 입력해 주세요.';
    }
  }

  String get completedHeadline {
    switch (this) {
      case QuickRequest.water:
        return '물을\n전달해드렸어요';
      case QuickRequest.phone:
        return '휴대폰을\n전달해드렸어요';
      case QuickRequest.tissue:
        return '티슈를\n전달해드렸어요';
      case QuickRequest.toilet:
        return '화장실 이동을\n도와드렸어요';
      case QuickRequest.directInput:
        return '요청 내용을\n전달했어요';
    }
  }

  String get progressSubtitle {
    switch (this) {
      case QuickRequest.water:
        return '곧 전달해드릴게요';
      case QuickRequest.phone:
        return '병동에서 바로 찾아볼게요';
      case QuickRequest.tissue:
        return '필요한 수량을 준비하고 있어요';
      case QuickRequest.toilet:
        return '곧 도와드릴게요';
      case QuickRequest.directInput:
        return '입력하신 내용을 확인하고 있어요';
    }
  }

  List<String> get progressSteps {
    switch (this) {
      case QuickRequest.water:
        return ['요청 확인', '물 찾는 중', '전달 완료'];
      case QuickRequest.phone:
        return ['요청 확인', '휴대폰 찾는 중', '전달 완료'];
      case QuickRequest.tissue:
        return ['요청 확인', '티슈 준비 중', '전달 완료'];
      case QuickRequest.toilet:
        return ['요청 확인', '이동 준비 중', '도움 완료'];
      case QuickRequest.directInput:
        return ['내용 확인', '의료진 전달', '확인 대기'];
    }
  }

  Color get accentColor {
    switch (this) {
      case QuickRequest.water:
        return ArmiColors.primary;
      case QuickRequest.phone:
        return const Color(0xFF86D8B1);
      case QuickRequest.tissue:
        return const Color(0xFF9BDEC0);
      case QuickRequest.toilet:
        return const Color(0xFF68C89B);
      case QuickRequest.directInput:
        return ArmiColors.primaryDeep;
    }
  }

  static QuickRequest? fromApiCode(String code) {
    switch (code.toUpperCase()) {
      case 'WATER':
        return QuickRequest.water;
      case 'PHONE':
        return QuickRequest.phone;
      case 'TISSUE':
        return QuickRequest.tissue;
      case 'TOILET':
        return QuickRequest.toilet;
      default:
        return null;
    }
  }
}
