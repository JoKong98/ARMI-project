# 발화자 검증 (Speaker Verification) 통합 가이드

## 개요

기존 ARMI 환자 앱에 sherpa_onnx 기반 온디바이스 발화자 검증 기능을 추가합니다.
환자의 음성을 등록하고, 이후 해당 환자의 목소리만 인식하여 명령을 처리합니다.

## 추가된 파일

```
lib/features/voice/
├── speaker_verification_service.dart   ← 핵심: 임베딩 추출/등록/검증
├── audio_capture_service.dart          ← PCM 오디오 캡처 (record 패키지)
└── (기존 파일들은 변경 없음)

lib/features/onboarding/
├── armi_speaker_enrollment_screen.dart ← 음성 등록 UI 화면
└── (기존 파일들은 변경 없음)

assets/models/
└── 3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx  ← 여기에 모델 배치
```

## 설정 방법

### 1. 의존성 설치

pubspec.yaml에 이미 추가되어 있습니다:

```yaml
sherpa_onnx: ^1.10.0
record: ^5.1.0
path_provider: ^2.1.0
```

```bash
flutter pub get
```

### 2. 모델 파일 다운로드

sherpa_onnx에서 제공하는 발화자 검증 모델을 다운로드하여 `assets/models/` 폴더에 배치합니다:

```bash
# 3D-Speaker 모델 (권장, 중국어 학습이지만 화자 임베딩은 언어 무관)
wget https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx

# 다운로드한 파일을 assets/models/ 에 복사
cp 3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx assets/models/
```

다른 모델을 사용하려면 `speaker_verification_service.dart`의 `_modelAssetPath` 상수를 변경하세요.

### 3. Android 설정

`android/app/build.gradle.kts`에서 minSdk가 23 이상인지 확인:

```kotlin
android {
    defaultConfig {
        minSdk = 23  // 또는 flutter.minSdkVersion (23 이상이면 OK)
    }
}
```

## 사용 방법

### 온보딩 플로우에 통합

기존 `ArmiVoiceScreen` 대신 `ArmiSpeakerEnrollmentScreen`을 사용하거나,
`ArmiWelcomeScreen`에서 네비게이션 대상을 변경합니다:

```dart
// armi_welcome_screen.dart 에서
import '../onboarding/armi_speaker_enrollment_screen.dart';

// 기존: ArmiVoiceScreen()
// 변경: ArmiSpeakerEnrollmentScreen()
Navigator.push(
  context,
  TossPageRoute(page: const ArmiSpeakerEnrollmentScreen()),
);
```

### 메인 화면에서 발화자 검증 사용

음성 명령 처리 전에 검증을 수행하려면:

```dart
import '../voice/speaker_verification_service.dart';
import '../voice/audio_capture_service.dart';

// 서비스 인스턴스 (앱 전역 또는 화면 단위)
final _verifier = SpeakerVerificationService();
final _audioCapture = AudioCaptureService();

// 초기화 (앱 시작 시 1회)
await _verifier.initialize();

// 음성 캡처 후 검증
await _audioCapture.startRecording();
// ... 2초 이상 녹음 ...
final samples = await _audioCapture.stopRecording();

if (samples != null && _verifier.verify(samples)) {
  // 본인 확인됨 → 명령 처리 진행
} else {
  // 본인 아님 → 무시 또는 경고
}
```

### 임계값 조정

```dart
// 기본값: 0.6 (높을수록 엄격)
_verifier.setThreshold(0.5);  // 더 관대하게
_verifier.setThreshold(0.7);  // 더 엄격하게
```

## 주의사항

1. **모델 파일 크기**: ONNX 모델은 약 30~80MB입니다. APK 크기에 영향을 줍니다.
2. **첫 실행 시 복사**: 앱 최초 실행 시 assets → cache 디렉토리로 모델을 복사하므로 약간의 시간이 소요됩니다.
3. **오디오 포맷**: 반드시 16kHz, 16-bit, Mono PCM 포맷이어야 합니다. `AudioCaptureService`가 이를 처리합니다.
4. **등록 환경**: 조용한 환경에서 등록하도록 안내해주세요. 소음이 많으면 임베딩 품질이 떨어집니다.
5. **기존 코드 영향 없음**: 기존 `ArmiVoiceEngine`, `NativeAndroidVoiceEngine` 등은 전혀 수정하지 않았습니다.
