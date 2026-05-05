class SessionMessagesResDto {
  const SessionMessagesResDto({
    required this.sessionId,
    required this.chatMessages,
  });

  final int sessionId;
  final List<ChatMessageItemDto> chatMessages;

  factory SessionMessagesResDto.fromJson(Map<String, dynamic> json) {
    return SessionMessagesResDto(
      sessionId: json['sessionId'] as int? ?? 0,
      chatMessages: (json['chatMessages'] as List<dynamic>? ?? const [])
          .map((item) => ChatMessageItemDto.fromJson(item as Map<String, dynamic>))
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
  final int requestId;
  final String speaker;
  final String text;
  final String createdAt;

  factory ChatMessageItemDto.fromJson(Map<String, dynamic> json) {
    return ChatMessageItemDto(
      chatMessageId: json['chatMessageId'] as int? ?? 0,
      requestId: json['requestId'] as int? ?? 0,
      speaker: json['speaker'] as String? ?? '',
      text: json['text'] as String? ?? '',
      createdAt: json['createdAt'] as String? ?? '',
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
