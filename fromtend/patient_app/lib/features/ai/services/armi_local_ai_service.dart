import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import '../models/patient_ai_analysis.dart';

class ArmiLocalAiService {
  ArmiLocalAiService({
    http.Client? client,
    String? baseUrl,
  })  : _client = client ?? http.Client(),
        _baseUrl = baseUrl ?? _resolveBaseUrl();

  static const String _baseUrlFromEnv = String.fromEnvironment(
    'OLLAMA_BASE_URL',
    defaultValue: '',
  );
  static const String _preferredModelFromEnv = String.fromEnvironment(
    'OLLAMA_MODEL',
    defaultValue: '',
  );

  final http.Client _client;
  final String _baseUrl;
  String? _cachedModelName;

  static String _resolveBaseUrl() {
    if (_baseUrlFromEnv.isNotEmpty) {
      return _baseUrlFromEnv;
    }

    if (kIsWeb) {
      return 'http://127.0.0.1:11434';
    }

    if (Platform.isAndroid) {
      return 'http://10.0.2.2:11434';
    }

    return 'http://127.0.0.1:11434';
  }

  Future<PatientAiAnalysis> analyzePatientRequest(String text) async {
    final trimmed = text.trim();
    if (trimmed.isEmpty) {
      return buildFallbackAnalysis(text);
    }

    debugPrint('[ARMI AI] ▶ 질문: $trimmed');

    try {
      final model = await _resolveModelName();
      if (model == null) {
        debugPrint('[ARMI AI] 모델 없음 → fallback');
        final fallback = buildFallbackAnalysis(trimmed);
        debugPrint('[ARMI AI] ◀ 응답(fallback): ${fallback.replyText}');
        return fallback;
      }

      debugPrint('[ARMI AI] 모델: $model');

      final response = await _client.post(
        Uri.parse('$_baseUrl/api/generate'),
        headers: const {
          HttpHeaders.contentTypeHeader: 'application/json',
        },
        body: jsonEncode({
          'model': model,
          'prompt': _buildPrompt(trimmed),
          'stream': false,
          'format': 'json',
          'options': {
            'temperature': 0.15,
            'num_predict': 220,
          },
        }),
      );

      if (response.statusCode != 200) {
        debugPrint('[ARMI AI] Ollama generate failed: ${response.statusCode}');
        final fallback = buildFallbackAnalysis(trimmed);
        debugPrint('[ARMI AI] ◀ 응답(fallback): ${fallback.replyText}');
        return fallback;
      }

      final payload = jsonDecode(response.body) as Map<String, dynamic>;
      final raw = (payload['response'] as String? ?? '').trim();
      debugPrint('[ARMI AI] raw JSON: $raw');

      final jsonText = _extractJsonObject(raw);
      if (jsonText == null) {
        debugPrint('[ARMI AI] JSON 파싱 실패 → fallback');
        final fallback = buildFallbackAnalysis(trimmed);
        debugPrint('[ARMI AI] ◀ 응답(fallback): ${fallback.replyText}');
        return fallback;
      }

      final parsed = jsonDecode(jsonText) as Map<String, dynamic>;
      final result = PatientAiAnalysis.fromJson(parsed, modelName: model).normalized();
      debugPrint('[ARMI AI] ◀ 응답: ${result.replyText}');
      debugPrint('[ARMI AI]   intent=${result.intent} targetCode=${result.targetCode} needsMission=${result.needsMission}');
      return result;
    } catch (error) {
      debugPrint('[ARMI AI] 오류: $error');
      final fallback = buildFallbackAnalysis(trimmed);
      debugPrint('[ARMI AI] ◀ 응답(fallback): ${fallback.replyText}');
      return fallback;
    }
  }

  Future<String?> _resolveModelName() async {
    if (_cachedModelName != null) {
      return _cachedModelName;
    }

    try {
      final response = await _client.get(
        Uri.parse('$_baseUrl/api/tags'),
        headers: const {
          HttpHeaders.acceptHeader: 'application/json',
        },
      );

      if (response.statusCode != 200) {
        debugPrint('Ollama tags failed: ${response.statusCode}');
        return null;
      }

      final payload = jsonDecode(response.body) as Map<String, dynamic>;
      final models =
          (payload['models'] as List<dynamic>? ?? const <dynamic>[])
              .whereType<Map<String, dynamic>>()
              .toList();

      if (models.isEmpty) {
        return null;
      }

      if (_preferredModelFromEnv.isNotEmpty) {
        final preferred = models.cast<Map<String, dynamic>>().firstWhere(
              (item) =>
                  (item['name'] as String?) == _preferredModelFromEnv ||
                  (item['model'] as String?) == _preferredModelFromEnv,
              orElse: () => const <String, dynamic>{},
            );
        final preferredName = (preferred['name'] as String?)?.trim();
        if (preferredName != null && preferredName.isNotEmpty) {
          _cachedModelName = preferredName;
          return _cachedModelName;
        }
      }

      for (final candidate in const [
        'qwen2.5:7b-instruct',
        'qwen2.5:7b',
        'qwen3:8b',
        'exaone3.5:7.8b',
        'gemma3:4b',
        'llama3.2:3b',
      ]) {
        final match = models.firstWhere(
          (item) =>
              (item['name'] as String?) == candidate ||
              (item['model'] as String?) == candidate,
          orElse: () => const <String, dynamic>{},
        );
        final modelName = (match['name'] as String?)?.trim();
        if (modelName != null && modelName.isNotEmpty) {
          _cachedModelName = modelName;
          return _cachedModelName;
        }
      }

      _cachedModelName = (models.first['name'] as String?)?.trim();
      return _cachedModelName;
    } catch (error) {
      debugPrint('Ollama model resolve error: $error');
      return null;
    }
  }

  String _buildPrompt(String text) {
    return '''
당신은 병상 보조 로봇 ARMI입니다.
한국어로만 답하고, 반드시 JSON 객체 하나만 출력하세요.
마크다운, 설명, 코드블록 없이 JSON만 출력하세요.

역할:
- 환자의 짧은 요청을 해석한다.
- 로봇 전달 요청인지, 간호사 호출인지, 의료진 메모 저장 성격인지 분류한다.
- 환자에게 들려줄 짧고 공손한 한 문장 응답을 만든다.

허용 intent:
- DELIVER_OBJECT
- CALL_NURSE
- SAVE_STAFF_MESSAGE
- SMALL_TALK

targetCode 규칙:
- 물/생수/마실 것 -> WATER
- 핸드폰/휴대폰/폰 -> PHONE
- 티슈/휴지 -> TISSUE
- 수건/타월 -> TOWEL
- 해당 없음 -> NONE

stepLabels 규칙:
- DELIVER_OBJECT 이면 3개 단계:
  ["요청 확인","물품 준비 중","전달 완료"]
- 그 외 intent면 빈 배열

progressMessage 규칙:
- DELIVER_OBJECT 이면 "ARMI가 {step} 단계를 진행하고 있어요."
- 그 외 intent면 빈 문자열

출력 JSON 스키마:
{
  "normalizedUserText": "사용자 요청을 자연스러운 한국어 문장으로 정리",
  "replyText": "환자에게 들려줄 한 문장 응답",
  "intent": "DELIVER_OBJECT | CALL_NURSE | SAVE_STAFF_MESSAGE | SMALL_TALK",
  "targetCode": "WATER | PHONE | TISSUE | TOWEL | NONE",
  "targetLabel": "물 | 핸드폰 | 티슈 | 수건 | null",
  "needsMission": true 또는 false,
  "isInquiry": true 또는 false,
  "stepLabels": ["..."],
  "progressMessage": "..."
}

분류 규칙:
- 물건 전달 요청이면 intent=DELIVER_OBJECT, needsMission=true, isInquiry=false
- 간호사/도와줘/아파요/급해요/살려줘 느낌이면 intent=CALL_NURSE, needsMission=false
- 통증 메모, 회진 메모, 문의 전달, 불편사항 전달이면 intent=SAVE_STAFF_MESSAGE, isInquiry=true
- 나머지는 intent=SMALL_TALK

사용자 입력:
$text
''';
  }

  String? _extractJsonObject(String raw) {
    final start = raw.indexOf('{');
    final end = raw.lastIndexOf('}');
    if (start == -1 || end == -1 || end <= start) {
      return null;
    }
    return raw.substring(start, end + 1);
  }

  void dispose() {
    _client.close();
  }
}

PatientAiAnalysis buildFallbackAnalysis(String text) {
  final trimmed = text.trim();
  final normalized = trimmed.replaceAll(' ', '');

  if (normalized.contains('물')) {
    return const PatientAiAnalysis(
      normalizedUserText: '물 좀 주세요.',
      replyText: '네, 물을 가져다드릴게요.',
      intent: 'DELIVER_OBJECT',
      targetCode: 'WATER',
      targetLabel: '물',
      needsMission: true,
      isInquiry: false,
      stepLabels: ['요청 확인', '물품 준비 중', '전달 완료'],
      progressMessage: 'ARMI가 {step} 단계를 진행하고 있어요.',
    );
  }

  if (normalized.contains('핸드폰') ||
      normalized.contains('휴대폰') ||
      normalized.contains('폰')) {
    return const PatientAiAnalysis(
      normalizedUserText: '핸드폰을 가져다주세요.',
      replyText: '네, 핸드폰을 가져다드릴게요.',
      intent: 'DELIVER_OBJECT',
      targetCode: 'PHONE',
      targetLabel: '핸드폰',
      needsMission: true,
      isInquiry: false,
      stepLabels: ['요청 확인', '물품 준비 중', '전달 완료'],
      progressMessage: 'ARMI가 {step} 단계를 진행하고 있어요.',
    );
  }

  if (normalized.contains('티슈') || normalized.contains('휴지')) {
    return const PatientAiAnalysis(
      normalizedUserText: '티슈를 가져다주세요.',
      replyText: '네, 티슈를 가져다드릴게요.',
      intent: 'DELIVER_OBJECT',
      targetCode: 'TISSUE',
      targetLabel: '티슈',
      needsMission: true,
      isInquiry: false,
      stepLabels: ['요청 확인', '물품 준비 중', '전달 완료'],
      progressMessage: 'ARMI가 {step} 단계를 진행하고 있어요.',
    );
  }

  if (normalized.contains('수건') || normalized.contains('타월')) {
    return const PatientAiAnalysis(
      normalizedUserText: '수건을 가져다주세요.',
      replyText: '네, 수건을 가져다드릴게요.',
      intent: 'DELIVER_OBJECT',
      targetCode: 'TOWEL',
      targetLabel: '수건',
      needsMission: true,
      isInquiry: false,
      stepLabels: ['요청 확인', '물품 준비 중', '전달 완료'],
      progressMessage: 'ARMI가 {step} 단계를 진행하고 있어요.',
    );
  }

  if (normalized.contains('간호사') ||
      normalized.contains('도와') ||
      normalized.contains('아파') ||
      normalized.contains('급해')) {
    return const PatientAiAnalysis(
      normalizedUserText: '간호사의 도움이 필요해요.',
      replyText: '간호사를 호출할게요.',
      intent: 'CALL_NURSE',
      targetCode: 'NONE',
      targetLabel: null,
      needsMission: false,
      isInquiry: false,
      stepLabels: [],
      progressMessage: '',
    );
  }

  if (normalized.contains('통증') ||
      normalized.contains('불편') ||
      normalized.contains('문의') ||
      normalized.contains('회진')) {
    return PatientAiAnalysis(
      normalizedUserText: trimmed.isEmpty ? '불편한 점이 있어요.' : trimmed,
      replyText: '말씀하신 내용을 기록해서 의료진에게 전달할게요.',
      intent: 'SAVE_STAFF_MESSAGE',
      targetCode: 'NONE',
      targetLabel: null,
      needsMission: false,
      isInquiry: true,
      stepLabels: const [],
      progressMessage: '',
    );
  }

  return PatientAiAnalysis(
    normalizedUserText: trimmed.isEmpty ? '요청 내용을 다시 말씀해 주세요.' : trimmed,
    replyText: '네, 말씀하신 내용을 확인했어요.',
    intent: 'SMALL_TALK',
    targetCode: 'NONE',
    targetLabel: null,
    needsMission: false,
    isInquiry: false,
    stepLabels: const [],
    progressMessage: '',
  );
}
