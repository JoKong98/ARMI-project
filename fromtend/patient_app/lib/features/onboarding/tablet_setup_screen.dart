import 'dart:math' show min;

import 'package:flutter/material.dart';

import '../../constants/armi_avatar_state.dart';
import '../../theme/armi_colors.dart';
import '../../widgets/armi_avatar_webview.dart';
import '../api/armi_api_exception.dart';
import '../api/armi_tablet_session_store.dart';
import '../api/models/armi_api_models.dart';
import '../api/repositories/spring_armi_api_repository.dart';
import 'armi_welcome_screen.dart';
import 'toss_page_route.dart';

class TabletSetupScreen extends StatefulWidget {
  const TabletSetupScreen({super.key});

  @override
  State<TabletSetupScreen> createState() => _TabletSetupScreenState();
}

class _TabletSetupScreenState extends State<TabletSetupScreen>
    with SingleTickerProviderStateMixin {
  final GlobalKey<ArmiAvatarWebViewState> _avatarKey =
      GlobalKey<ArmiAvatarWebViewState>();

  final TextEditingController _tabletIdCtrl = TextEditingController(
    text: 'TAB-001',
  );

  final TextEditingController _setupPasswordCtrl = TextEditingController(
    text: 'hospital-setup-password',
  );

  final SpringArmiApiRepository _repo = SpringArmiApiRepository();

  bool _isLoading = false;
  String? _errorText;

  late final AnimationController _fadeCtrl;
  late final Animation<double> _fadeAnim;
  late final Animation<double> _scaleAnim;

  @override
  void initState() {
    super.initState();

    _fadeCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 700),
    );

    _fadeAnim = CurvedAnimation(
      parent: _fadeCtrl,
      curve: Curves.easeOut,
    );

    _scaleAnim = Tween<double>(begin: 0.92, end: 1.0).animate(
      CurvedAnimation(
        parent: _fadeCtrl,
        curve: Curves.easeOutBack,
      ),
    );

    _fadeCtrl.forward();
  }

  @override
  void dispose() {
    _tabletIdCtrl.dispose();
    _setupPasswordCtrl.dispose();
    _fadeCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final tabletId = _tabletIdCtrl.text.trim();
    final setupPassword = _setupPasswordCtrl.text.trim();

    if (tabletId.isEmpty || setupPassword.isEmpty) {
      await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.confused);

      if (!mounted) return;

      setState(() {
        _errorText = '태블릿 ID와 설치 비밀번호를 모두 입력해 주세요.';
      });
      return;
    }

    final navigator = Navigator.of(context);

    setState(() {
      _isLoading = true;
      _errorText = null;
    });

    await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.thinking);

    bool authDone = false;

    try {
      debugPrint('[TABLET SETUP] SUBMIT START');
      debugPrint('[TABLET SETUP] tabletId=$tabletId');
      debugPrint('[TABLET SETUP] setupPassword=$setupPassword');

      final result = await _repo.setupTabletAuth(
        TabletSetupAuthReqDto(
          tabletId: tabletId,
          setupPassword: setupPassword,
        ),
      );

      authDone = true;

      debugPrint('[TABLET SETUP] AUTH DONE');
      debugPrint('[TABLET SETUP] result.tabletId=${result.tabletId}');
      debugPrint(
        '[TABLET SETUP] storedTokenExists=${ArmiTabletSessionStore.accessToken?.isNotEmpty == true}',
      );

      final snapshot = await _repo.fetchHomeSnapshot(result.tabletId);

      ArmiTabletSessionStore.saveHomeSnapshot(snapshot);

      debugPrint('[TABLET SETUP] HOME SNAPSHOT DONE');
      debugPrint('[TABLET SETUP] snapshot.tabletId=${snapshot.tabletId}');
      debugPrint('[TABLET SETUP] snapshot.patientId=${snapshot.patientId}');
      debugPrint('[TABLET SETUP] snapshot.robotId=${snapshot.robotId}');

      if (!mounted) return;

      navigator.pushReplacement(
        TossPageRoute(page: const ArmiWelcomeScreen()),
      );
    } on ArmiApiException catch (e) {
      debugPrint('[TABLET SETUP] ArmiApiException');
      debugPrint('[TABLET SETUP] statusCode=${e.statusCode}');
      debugPrint('[TABLET SETUP] message=${e.message}');
      debugPrint('[TABLET SETUP] authDone=$authDone');

      await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.confused);

      if (!mounted) return;

      setState(() {
        if (e.statusCode == 0) {
          _errorText = e.message;
        } else if (!authDone) {
          _errorText = '태블릿 ID 또는 설치 비밀번호가 올바르지 않습니다.';
        } else if (e.statusCode == 401) {
          _errorText = '인증 정보가 유효하지 않습니다. 다시 등록해 주세요.';
        } else {
          _errorText = '홈 정보를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.';
        }
      });
    } catch (e, stackTrace) {
      debugPrint('[TABLET SETUP] UNKNOWN ERROR: $e');
      debugPrint('[TABLET SETUP] STACK: $stackTrace');
      debugPrint('[TABLET SETUP] authDone=$authDone');

      await _avatarKey.currentState?.setAvatarState(ArmiAvatarState.confused);

      if (!mounted) return;

      setState(() {
        _errorText = authDone
            ? '홈 정보를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.'
            : '태블릿 ID 또는 설치 비밀번호가 올바르지 않습니다.';
      });
    } finally {
      if (mounted) {
        setState(() => _isLoading = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.white,
      body: SafeArea(
        child: LayoutBuilder(
          builder: (ctx, c) {
            final w = c.maxWidth;
            final h = c.maxHeight;

            final avatarSize = min(w * 0.62, h * 0.88).clamp(220.0, 820.0);
            final avatarCY = h * 0.41;

            final hPad = w * 0.075;

            final titleSize = min(h * 0.056, w * 0.039).clamp(30.0, 58.0);
            final bodySize = min(h * 0.026, w * 0.019).clamp(15.0, 24.0);

            final fieldHeight = (h * 0.076).clamp(54.0, 72.0);
            final buttonHeight = (h * 0.080).clamp(56.0, 76.0);

            final formMaxWidth = min(w * 0.72, 680.0);

            return FadeTransition(
              opacity: _fadeAnim,
              child: ScaleTransition(
                scale: _scaleAnim,
                child: Stack(
                  clipBehavior: Clip.hardEdge,
                  children: [
                    Positioned.fill(
                      child: Image.asset(
                        'assets/images/armi_onboarding_bg_blue.png',
                        fit: BoxFit.cover,
                        alignment: Alignment.center,
                      ),
                    ),
                    Positioned.fill(
                      child: DecoratedBox(
                        decoration: BoxDecoration(
                          gradient: LinearGradient(
                            begin: Alignment.topCenter,
                            end: Alignment.bottomCenter,
                            colors: [
                              Colors.white.withValues(alpha: 0.06),
                              Colors.white.withValues(alpha: 0.00),
                              Colors.white.withValues(alpha: 0.26),
                            ],
                            stops: const [0.0, 0.48, 1.0],
                          ),
                        ),
                      ),
                    ),
                    Positioned(
                      top: h * 0.020,
                      left: hPad,
                      child: Container(
                        padding: EdgeInsets.symmetric(
                          horizontal: h * 0.018,
                          vertical: h * 0.009,
                        ),
                        decoration: BoxDecoration(
                          color: ArmiColors.primaryTint.withValues(alpha: 0.88),
                          borderRadius: BorderRadius.circular(20),
                          border: Border.all(
                            color: Colors.white.withValues(alpha: 0.80),
                          ),
                          boxShadow: [
                            BoxShadow(
                              color: ArmiColors.primary.withValues(alpha: 0.08),
                              blurRadius: 18,
                              offset: const Offset(0, 8),
                            ),
                          ],
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Container(
                              width: h * 0.010,
                              height: h * 0.010,
                              decoration: const BoxDecoration(
                                color: ArmiColors.primary,
                                shape: BoxShape.circle,
                              ),
                            ),
                            SizedBox(width: h * 0.007),
                            Text(
                              'ARMI Tablet Setup',
                              style: TextStyle(
                                fontSize: h * 0.019,
                                fontWeight: FontWeight.w700,
                                color: ArmiColors.primaryDeep,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                    Positioned(
                      left: (w - avatarSize) / 2,
                      top: avatarCY - avatarSize / 2,
                      width: avatarSize,
                      height: avatarSize,
                      child: ArmiAvatarWebView(
                        key: _avatarKey,
                        initialState: ArmiAvatarState.idle,
                      ),
                    ),
                    Positioned(
                      left: 0,
                      right: 0,
                      top: h * 0.34,
                      child: Center(
                        child: Container(
                          constraints: BoxConstraints(
                            maxWidth: min(w * 0.72, 520.0),
                          ),
                          padding: EdgeInsets.symmetric(
                            horizontal: h * 0.024,
                            vertical: h * 0.018,
                          ),
                          decoration: BoxDecoration(
                            color: Colors.white.withValues(alpha: 0.68),
                            borderRadius: BorderRadius.circular(28),
                            border: Border.all(
                              color: Colors.white.withValues(alpha: 0.82),
                            ),
                            boxShadow: [
                              BoxShadow(
                                color: ArmiColors.primary.withValues(
                                  alpha: 0.05,
                                ),
                                blurRadius: 16,
                                offset: const Offset(0, 8),
                              ),
                            ],
                          ),
                          child: Column(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Text(
                                '안녕하세요.\n저는 ARMI예요.',
                                textAlign: TextAlign.center,
                                style: TextStyle(
                                  fontSize: titleSize,
                                  fontWeight: FontWeight.w800,
                                  color: ArmiColors.primaryDeep,
                                  letterSpacing: -1.0,
                                  height: 1.10,
                                ),
                              ),
                              SizedBox(height: h * 0.008),
                              Text(
                                '태블릿 정보를 등록해 주세요.',
                                textAlign: TextAlign.center,
                                style: TextStyle(
                                  fontSize: bodySize,
                                  fontWeight: FontWeight.w600,
                                  color: ArmiColors.textSecondary,
                                  height: 1.3,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                    Positioned(
                      left: 0,
                      right: 0,
                      bottom: 0,
                      child: Container(
                        padding: EdgeInsets.fromLTRB(
                          hPad,
                          h * 0.020,
                          hPad,
                          h * 0.018,
                        ),
                        decoration: BoxDecoration(
                          gradient: LinearGradient(
                            begin: Alignment.topCenter,
                            end: Alignment.bottomCenter,
                            colors: [
                              Colors.white.withValues(alpha: 0.00),
                              Colors.white.withValues(alpha: 0.62),
                              Colors.white.withValues(alpha: 0.90),
                            ],
                            stops: const [0.0, 0.30, 1.0],
                          ),
                        ),
                        child: Center(
                          child: ConstrainedBox(
                            constraints: BoxConstraints(
                              maxWidth: formMaxWidth,
                            ),
                            child: Column(
                              mainAxisSize: MainAxisSize.min,
                              crossAxisAlignment: CrossAxisAlignment.stretch,
                              children: [
                                _SetupTextField(
                                  controller: _tabletIdCtrl,
                                  hintText: '예: TAB-001',
                                  label: '태블릿 ID',
                                  icon: Icons.tablet_mac_rounded,
                                  height: fieldHeight,
                                  obscureText: false,
                                ),
                                SizedBox(height: h * 0.012),
                                _SetupTextField(
                                  controller: _setupPasswordCtrl,
                                  hintText: '설치 비밀번호',
                                  label: '설치 비밀번호',
                                  icon: Icons.lock_rounded,
                                  height: fieldHeight,
                                  obscureText: true,
                                ),
                                if (_errorText != null) ...[
                                  SizedBox(height: h * 0.012),
                                  AnimatedSwitcher(
                                    duration: const Duration(milliseconds: 220),
                                    child: Container(
                                      key: ValueKey(_errorText),
                                      padding: EdgeInsets.symmetric(
                                        horizontal: h * 0.018,
                                        vertical: h * 0.010,
                                      ),
                                      decoration: BoxDecoration(
                                        color: ArmiColors.emergency.withValues(
                                          alpha: 0.10,
                                        ),
                                        borderRadius: BorderRadius.circular(18),
                                        border: Border.all(
                                          color:
                                              ArmiColors.emergency.withValues(
                                            alpha: 0.24,
                                          ),
                                        ),
                                      ),
                                      child: Row(
                                        mainAxisAlignment:
                                            MainAxisAlignment.center,
                                        children: [
                                          Icon(
                                            Icons.error_outline_rounded,
                                            size: h * 0.024,
                                            color: ArmiColors.emergency,
                                          ),
                                          SizedBox(width: h * 0.008),
                                          Flexible(
                                            child: Text(
                                              _errorText!,
                                              textAlign: TextAlign.center,
                                              style: TextStyle(
                                                fontSize: bodySize * 0.92,
                                                fontWeight: FontWeight.w700,
                                                color: ArmiColors.emergency,
                                                height: 1.3,
                                              ),
                                            ),
                                          ),
                                        ],
                                      ),
                                    ),
                                  ),
                                ],
                                SizedBox(height: h * 0.018),
                                SizedBox(
                                  width: double.infinity,
                                  height: buttonHeight,
                                  child: ElevatedButton.icon(
                                    onPressed: _isLoading ? null : _submit,
                                    icon: Icon(
                                      _isLoading
                                          ? Icons.auto_awesome_rounded
                                          : Icons.arrow_forward_rounded,
                                      size: h * 0.034,
                                    ),
                                    label: Text(
                                      _isLoading ? '등록 중...' : '태블릿 등록하기',
                                      style: TextStyle(
                                        fontSize: bodySize * 1.02,
                                        fontWeight: FontWeight.w800,
                                        letterSpacing: -0.4,
                                      ),
                                    ),
                                    style: ElevatedButton.styleFrom(
                                      backgroundColor: ArmiColors.primary,
                                      foregroundColor: Colors.white,
                                      elevation: 0,
                                      disabledBackgroundColor:
                                          ArmiColors.primary.withValues(
                                        alpha: 0.72,
                                      ),
                                      disabledForegroundColor:
                                          Colors.white.withValues(alpha: 0.88),
                                      shape: RoundedRectangleBorder(
                                        borderRadius: BorderRadius.circular(
                                          buttonHeight / 2,
                                        ),
                                      ),
                                    ),
                                  ),
                                ),
                                SizedBox(height: h * 0.010),
                                Text(
                                  '등록 후 ARMI 온보딩으로 이동합니다.',
                                  textAlign: TextAlign.center,
                                  style: TextStyle(
                                    fontSize: bodySize * 0.86,
                                    fontWeight: FontWeight.w500,
                                    color: ArmiColors.textMuted,
                                    height: 1.3,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            );
          },
        ),
      ),
    );
  }
}

class _SetupTextField extends StatelessWidget {
  const _SetupTextField({
    required this.controller,
    required this.hintText,
    required this.label,
    required this.icon,
    required this.height,
    required this.obscureText,
  });

  final TextEditingController controller;
  final String hintText;
  final String label;
  final IconData icon;
  final double height;
  final bool obscureText;

  @override
  Widget build(BuildContext context) {
    return Container(
      height: height,
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.88),
        borderRadius: BorderRadius.circular(24),
        border: Border.all(
          color: ArmiColors.border.withValues(alpha: 0.88),
        ),
        boxShadow: [
          BoxShadow(
            color: ArmiColors.primary.withValues(alpha: 0.05),
            blurRadius: 14,
            offset: const Offset(0, 6),
          ),
        ],
      ),
      child: TextField(
        controller: controller,
        obscureText: obscureText,
        style: const TextStyle(
          fontSize: 18,
          fontWeight: FontWeight.w600,
          color: ArmiColors.textPrimary,
        ),
        decoration: InputDecoration(
          border: InputBorder.none,
          contentPadding: const EdgeInsets.symmetric(
            horizontal: 20,
            vertical: 16,
          ),
          prefixIcon: Icon(
            icon,
            color: ArmiColors.primary,
          ),
          labelText: label,
          hintText: hintText,
          labelStyle: const TextStyle(
            color: ArmiColors.textSecondary,
            fontWeight: FontWeight.w600,
          ),
          hintStyle: const TextStyle(
            color: ArmiColors.textMuted,
            fontWeight: FontWeight.w500,
          ),
        ),
      ),
    );
  }
}