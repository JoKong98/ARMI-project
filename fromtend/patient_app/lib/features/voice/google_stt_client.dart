import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import '../config/local_config.dart';

/// Google Cloud Speech-to-Text REST API v1 클라이언트.
///
/// POST https://speech.googleapis.com/v1/speech:recognize?key={apiKey}
/// encoding: LINEAR16, sampleRateHertz: 16000, languageCode: ko-KR
///
/// API 키는 LocalConfig.googleSttApiKey 에서 읽는다
/// (assets/config/local_secrets.json, gitignored).
class GoogleSttClient {
  static const _endpoint =
      'https://speech.googleapis.com/v1/speech:recognize';

  /// [linear16Bytes]: 16-bit PCM little-endian bytes (captureWithVad 결과).
  /// [sampleRate]: 샘플레이트 (기본 16000).
  /// @return 인식된 텍스트, API 키 없음·오류·무음 시 null.
  Future<String?> transcribe(
    Uint8List? linear16Bytes, {
    int sampleRate = 16000,
  }) async {
    final apiKey = LocalConfig.googleSttApiKey;
    if (apiKey == null || apiKey.isEmpty || apiKey.startsWith('YOUR_')) {
      debugPrint('[GOOGLE STT] API key missing or placeholder → skip');
      return null;
    }
    if (linear16Bytes == null || linear16Bytes.isEmpty) {
      debugPrint('[GOOGLE STT] linear16Bytes null or empty → skip');
      return null;
    }

    final audioContent = base64Encode(linear16Bytes);
    final body = jsonEncode({
      'config': {
        'encoding': 'LINEAR16',
        'sampleRateHertz': sampleRate,
        'languageCode': 'ko-KR',
        'model': 'default',
      },
      'audio': {'content': audioContent},
    });

    debugPrint(
      '[GOOGLE STT] request bytes=${linear16Bytes.length} sampleRate=$sampleRate '
      't=${DateTime.now().millisecondsSinceEpoch}',
    );
    try {
      final response = await http
          .post(
            Uri.parse('$_endpoint?key=$apiKey'),
            headers: {'Content-Type': 'application/json'},
            body: body,
          )
          .timeout(const Duration(seconds: 15));

      debugPrint('[GOOGLE STT] status=${response.statusCode} t=${DateTime.now().millisecondsSinceEpoch}');
      if (response.statusCode != 200) {
        final snippet = response.body.length > 300
            ? response.body.substring(0, 300)
            : response.body;
        debugPrint('[GOOGLE STT] error body=$snippet');
        return null;
      }

      final json = jsonDecode(response.body) as Map<String, dynamic>;
      final results = json['results'] as List<dynamic>?;
      if (results == null || results.isEmpty) {
        debugPrint('[GOOGLE STT] no results (silence?)');
        return null;
      }
      final transcript =
          (results[0]['alternatives'] as List<dynamic>?)?.firstOrNull?['transcript'] as String?;
      debugPrint('[GOOGLE STT] transcript="$transcript"');
      return transcript;
    } catch (e) {
      debugPrint('[GOOGLE STT] exception: $e');
      return null;
    }
  }
}
