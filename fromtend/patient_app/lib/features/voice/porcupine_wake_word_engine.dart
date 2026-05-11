import 'armi_wake_word_engine.dart';

class PorcupineWakeWordEngine implements ArmiWakeWordEngine {
  @override
  bool get isListening => false;

  @override
  Future<void> initialize() async {
    // TODO: Implement with Picovoice AccessKey and wake word assets.
  }

  @override
  Future<void> startListening({
    required Future<void> Function() onWakeWordDetected,
  }) async {
    // TODO: Connect PorcupineManager.start() after assets are prepared.
  }

  @override
  Future<void> stopListening() async {
    // TODO: Connect PorcupineManager.stop() after assets are prepared.
  }

  @override
  Future<void> dispose() async {
    // TODO: Connect PorcupineManager.delete() after assets are prepared.
  }
}
