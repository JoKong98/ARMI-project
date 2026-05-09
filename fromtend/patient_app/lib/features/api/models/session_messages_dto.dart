class SessionMessagesResDto {
  const SessionMessagesResDto({
    required this.sessionId,
    required this.chatMessages,
  });

  final int sessionId;
  final List<ChatMessageItemDto> chatMessages;

  factory SessionMessagesResDto.fromJson(Map<String, dynamic> json) {
    int asInt(dynamic value) {
      if (value is int) return value;
      if (value is num) return value.toInt();
      return 0;
    }

    final messages = json['chatMessages'];

    return SessionMessagesResDto(
      sessionId: asInt(json['sessionId']),
      chatMessages: (messages is List ? messages : const <dynamic>[])
          .whereType<Map>()
          .map(
            (item) => ChatMessageItemDto.fromJson(
              Map<String, dynamic>.from(item),
            ),
          )
          .toList(),
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'sessionId': sessionId,
      'chatMessages': chatMessages.map((item) => item.toJson()).toList(),
    };
  }
}

class ChatMessageItemDto {
  const ChatMessageItemDto({
    required this.chatMessageId,
    required this.requestId,
    required this.speaker,
    required this.text,
    required this.createdAt,
  });

  final int chatMessageId;
  final int? requestId;
  final String speaker;
  final String text;
  final String? createdAt;

  factory ChatMessageItemDto.fromJson(Map<String, dynamic> json) {
    int? asNullableInt(dynamic value) {
      if (value is int) return value;
      if (value is num) return value.toInt();
      return null;
    }

    return ChatMessageItemDto(
      chatMessageId: asNullableInt(json['chatMessageId']) ?? 0,
      requestId: asNullableInt(json['requestId']),
      speaker: json['speaker'] as String? ?? '',
      text: json['text'] as String? ?? '',
      createdAt: json['createdAt'] as String?,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'chatMessageId': chatMessageId,
      'requestId': requestId,
      'speaker': speaker,
      'text': text,
      'createdAt': createdAt,
    };
  }
}
