import 'package:flutter/material.dart';

import '../../../theme/armi_colors.dart';

enum QuickRequest {
  water,
  phone,
  tissue,
  restroom,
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
      case QuickRequest.restroom:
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
      case QuickRequest.restroom:
        return 'RESTROOM';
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
      case QuickRequest.restroom:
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
      case QuickRequest.restroom:
        return '화장실 데려다줘';
      case QuickRequest.directInput:
        return '직접 입력하기';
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
      case QuickRequest.restroom:
        return '화장실로\n안내하고 있어요';
      case QuickRequest.directInput:
        return '요청 내용을\n전달하고 있어요';
    }
  }

  String get confirmHeadline {
    switch (this) {
      case QuickRequest.water:
        return '물을 가져다드릴까요?';
      case QuickRequest.phone:
        return '휴대폰을 가져다드릴까요?';
      case QuickRequest.tissue:
        return '티슈를 가져다드릴까요?';
      case QuickRequest.restroom:
        return '화장실로 안내해드릴까요?';
      case QuickRequest.directInput:
        return '입력하신 내용을 전달할까요?';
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
      case QuickRequest.restroom:
        return '화장실로\n안내해드렸어요';
      case QuickRequest.directInput:
        return '요청 내용을\n전달했어요';
    }
  }

  String get progressSubtitle {
    switch (this) {
      case QuickRequest.water:
        return '곧 전달해드릴게요.';
      case QuickRequest.phone:
        return '병동에서 바로 찾아볼게요.';
      case QuickRequest.tissue:
        return '필요한 수량을 준비하고 있어요.';
      case QuickRequest.restroom:
        return '보호자나 간호사가 도와드릴게요.';
      case QuickRequest.directInput:
        return '입력하신 내용을 확인하고 있어요.';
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
      case QuickRequest.restroom:
        return ['요청 확인', '직원 호출 중', '안내 완료'];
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
      case QuickRequest.restroom:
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
      case 'RESTROOM':
        return QuickRequest.restroom;
      default:
        return null;
    }
  }
}
