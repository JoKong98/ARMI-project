import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

/// 앱 로컬 설정 로더.
///
/// [assets/config/local_secrets.json] (gitignored) 에서 API 키 등을 로드한다.
/// main()의 WidgetsFlutterBinding.ensureInitialized() 이후에 [load]를 호출한다.
class LocalConfig {
  LocalConfig._();

  static String? _googleSttApiKey;

  /// Google Cloud STT API 키. [load] 호출 전에는 null.
  static String? get googleSttApiKey => _googleSttApiKey;

  /// main()에서 한 번 호출한다. 파일이 없거나 파싱에 실패해도 앱은 정상 동작
  /// (Google STT 기능만 비활성화된다).
  static Future<void> load() async {
    try {
      final raw = await rootBundle.loadString('assets/config/local_secrets.json');
      final map = jsonDecode(raw) as Map<String, dynamic>;
      _googleSttApiKey = map['google_stt_api_key'] as String?;
      debugPrint('[LocalConfig] loaded googleSttApiKey=${_googleSttApiKey != null ? "set" : "null"}');
    } catch (e) {
      debugPrint('[LocalConfig] load failed (file missing?): $e');
    }
  }
}
