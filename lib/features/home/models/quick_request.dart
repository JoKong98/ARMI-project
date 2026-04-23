import 'package:flutter/material.dart';

enum QuickRequest {
  water,
  phone,
  tissue,
  towel,
  directInput,
}

extension QuickRequestX on QuickRequest {
  String get label {
    switch (this) {
      case QuickRequest.water:
        return '물';
      case QuickRequest.phone:
        return '핸드폰';
      case QuickRequest.tissue:
        return '티슈';
      case QuickRequest.towel:
        return '수건';
      case QuickRequest.directInput:
        return '직접입력';
    }
  }

  IconData get icon {
    switch (this) {
      case QuickRequest.water:
        return Icons.water_drop_rounded;
      case QuickRequest.phone:
        return Icons.smartphone_rounded;
      case QuickRequest.tissue:
        return Icons.inventory_2_outlined;
      case QuickRequest.towel:
        return Icons.checkroom_rounded;
      case QuickRequest.directInput:
        return Icons.edit_note_rounded;
    }
  }

  Color get accentColor {
    switch (this) {
      case QuickRequest.water:
        return const Color(0xFF5FA7E5);
      case QuickRequest.phone:
        return const Color(0xFF6AB1DE);
      case QuickRequest.tissue:
        return const Color(0xFF79C991);
      case QuickRequest.towel:
        return const Color(0xFF74C19A);
      case QuickRequest.directInput:
        return const Color(0xFF5C9FD4);
    }
  }

  Color get backgroundColor {
    switch (this) {
      case QuickRequest.water:
        return const Color(0xFFF1F8FE);
      case QuickRequest.phone:
        return const Color(0xFFF0F8FC);
      case QuickRequest.tissue:
        return const Color(0xFFF1FBF5);
      case QuickRequest.towel:
        return const Color(0xFFF2FAF6);
      case QuickRequest.directInput:
        return const Color(0xFFF2F8FD);
    }
  }

  String get progressTitle {
    switch (this) {
      case QuickRequest.water:
        return '물을 준비하고 있어요';
      case QuickRequest.phone:
        return '핸드폰을 가져오고 있어요';
      case QuickRequest.tissue:
        return '티슈를 준비하고 있어요';
      case QuickRequest.towel:
        return '수건을 가져오고 있어요';
      case QuickRequest.directInput:
        return '요청 내용을 확인하고 있어요';
    }
  }

  String get progressSubtitle {
    switch (this) {
      case QuickRequest.water:
        return '병실 직원이 곧 도착할 수 있도록 준비 중이에요';
      case QuickRequest.phone:
        return '현재 위치를 확인하고 바로 전달할게요';
      case QuickRequest.tissue:
        return '가까운 위치에서 필요한 물품을 준비하고 있어요';
      case QuickRequest.towel:
        return '요청하신 수건을 전달할 수 있도록 이동 중이에요';
      case QuickRequest.directInput:
        return '입력하신 내용을 바탕으로 다음 단계를 준비합니다';
    }
  }
}
