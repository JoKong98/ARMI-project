import 'armi_wake_word_engine.dart';

class MockWakeWordEngine implements ArmiWakeWordEngine {
  bool _isListening = false;
  Future<void> Function()? _onWakeWordDetected;

  @override
  bool get isListening => _isListening;

  @override
  Future<void> initialize() async {}

  @override
  Future<void> startListening({
    required Future<void> Function() onWakeWordDetected,
  }) async {
    _onWakeWordDetected = onWakeWordDetected;
    _isListening = true;
  }

  @override
  Future<void> stopListening() async {
    _isListening = false;
  }

  Future<void> simulateWakeWord() async {
    if (!_isListening) {
      return;
    }

    await _onWakeWordDetected?.call();
  }

  @override
  Future<void> dispose() async {
    _onWakeWordDetected = null;
    _isListening = false;
  }
}
