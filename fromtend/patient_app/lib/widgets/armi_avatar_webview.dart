import 'package:flutter/material.dart';
import 'package:webview_flutter/webview_flutter.dart';

import '../constants/armi_avatar_state.dart';
import '../theme/armi_colors.dart';

class ArmiAvatarWebView extends StatefulWidget {
  const ArmiAvatarWebView({
    super.key,
    this.initialState = ArmiAvatarState.idle,
    this.onLoaded,
    this.assetPath = 'assets/armi/armi_avatar_v18_front_slight_top_service.html',
  });

  final String initialState;
  final ValueChanged<bool>? onLoaded;
  final String assetPath;

  @override
  State<ArmiAvatarWebView> createState() => ArmiAvatarWebViewState();
}

class ArmiAvatarWebViewState extends State<ArmiAvatarWebView> {
  WebViewController? _controller;
  bool _isReady = false;
  bool _hasError = false;
  bool _isWidgetTest = false;
  String? _pendingState;

  @override
  void initState() {
    super.initState();
    assert(() {
      final bindingName = WidgetsBinding.instance.runtimeType.toString();
      _isWidgetTest = bindingName.contains('TestWidgetsFlutterBinding');
      return true;
    }());

    if (_isWidgetTest) {
      return;
    }

    _controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(const Color(0x00000000))
      ..setNavigationDelegate(
        NavigationDelegate(
          onPageFinished: (_) async {
            _isReady = true;
            widget.onLoaded?.call(true);
            await _controller?.runJavaScript('''
              document.documentElement.style.background = 'transparent';
              document.body.style.background = 'transparent';
              const bg = document.querySelector('.armi-bg');
              if (bg) bg.style.display = 'none';
              const label = document.getElementById('state-label');
              if (label) label.style.display = 'none';
              const ui = document.getElementById('ui');
              if (ui) ui.style.display = 'none';
            ''');
            final nextState = _pendingState ?? widget.initialState;
            _pendingState = null;
            await setAvatarState(nextState);
          },
          onWebResourceError: (error) {
            debugPrint('Avatar webview load error: ${error.description}');
            if (!mounted) return;
            setState(() => _hasError = true);
            widget.onLoaded?.call(false);
          },
        ),
      )
      ..loadFlutterAsset(widget.assetPath);
  }

  Future<void> setAvatarState(String state) async {
    if (_hasError) return;
    if (!_isReady) {
      _pendingState = state;
      return;
    }
    final escaped = state.replaceAll("'", r"\'");
    try {
      await _controller?.runJavaScript("window.setArmiState('$escaped');");
    } catch (error) {
      debugPrint('Avatar state update failed: $error');
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_isWidgetTest) {
      return Container(
        decoration: BoxDecoration(
          color: ArmiColors.backgroundSoft,
          borderRadius: BorderRadius.circular(28),
          border: Border.all(color: ArmiColors.border),
        ),
        alignment: Alignment.center,
        child: const Icon(
          Icons.grid_view_rounded,
          size: 80,
          color: ArmiColors.clinicalBlue,
        ),
      );
    }

    if (_hasError) {
      return Container(
        decoration: BoxDecoration(
          color: ArmiColors.surface,
          borderRadius: BorderRadius.circular(28),
          border: Border.all(color: ArmiColors.border),
        ),
        alignment: Alignment.center,
        child: const Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.grid_view_rounded, size: 64, color: ArmiColors.textMuted),
            SizedBox(height: 16),
            Text(
              'ARMI 아바타를 불러오지 못했어요.',
              style: TextStyle(
                fontSize: 24,
                fontWeight: FontWeight.w700,
                color: ArmiColors.textSecondary,
              ),
            ),
          ],
        ),
      );
    }

    return RepaintBoundary(
      child: IgnorePointer(
        child: ClipRRect(
          borderRadius: BorderRadius.circular(28),
          child: WebViewWidget(controller: _controller!),
        ),
      ),
    );
  }
}
