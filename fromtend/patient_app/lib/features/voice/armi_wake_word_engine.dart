abstract class ArmiWakeWordEngine {
  Future<void> initialize();

  Future<void> startListening({
    required Future<void> Function() onWakeWordDetected,
  });

  Future<void> stopListening();

  Future<void> dispose();

  bool get isListening;
}
