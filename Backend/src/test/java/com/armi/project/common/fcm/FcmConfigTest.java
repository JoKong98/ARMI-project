package com.armi.project.common.fcm;

import static org.assertj.core.api.Assertions.assertThat;

import java.lang.reflect.Method;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Profile;

class FcmConfigTest {

	private final ApplicationContextRunner contextRunner = new ApplicationContextRunner()
		.withUserConfiguration(FcmConfig.class);

	@Test
	@DisplayName("app.fcm.enabled=false이면 DisabledFcmClient bean을 사용한다")
	void disabledClientIsUsedWhenFcmDisabled() {
		contextRunner
			.withPropertyValues(
				"spring.profiles.active=prod",
				"app.fcm.enabled=false"
			)
			.run(context -> {
				assertThat(context).hasSingleBean(FcmClient.class);
				assertThat(context).hasSingleBean(DisabledFcmClient.class);
				assertThat(context.getBean(FcmClient.class)).isInstanceOf(DisabledFcmClient.class);
				assertThat(context).doesNotHaveBean(FakeFcmClient.class);
				assertThat(context).doesNotHaveBean(FirebaseAdminFcmClient.class);
			});
	}

	@Test
	@DisplayName("test profile에서 enabled=true이면 FakeFcmClient를 사용하고 FirebaseAdminFcmClient는 생성하지 않는다")
	void testProfileUsesFakeClientWhenEnabled() {
		contextRunner
			.withPropertyValues(
				"spring.profiles.active=test",
				"app.fcm.enabled=true"
			)
			.run(context -> {
				assertThat(context).hasSingleBean(FcmClient.class);
				assertThat(context).hasSingleBean(FakeFcmClient.class);
				assertThat(context.getBean(FcmClient.class)).isInstanceOf(FakeFcmClient.class);
				assertThat(context).doesNotHaveBean(FirebaseAdminFcmClient.class);
				assertThat(context).doesNotHaveBean(DisabledFcmClient.class);
			});
	}

	@Test
	@DisplayName("local profile에서 enabled=true이면 FakeFcmClient를 사용한다")
	void localProfileUsesFakeClientWhenEnabled() {
		contextRunner
			.withPropertyValues(
				"spring.profiles.active=local",
				"app.fcm.enabled=true"
			)
			.run(context -> {
				assertThat(context).hasSingleBean(FcmClient.class);
				assertThat(context.getBean(FcmClient.class)).isInstanceOf(FakeFcmClient.class);
			});
	}

	@Test
	@DisplayName("prod profile에서는 enabled=false인 경우에도 FakeFcmClient가 생성되지 않는다")
	void prodProfileDoesNotUseFakeClientWhenDisabled() {
		contextRunner
			.withPropertyValues(
				"spring.profiles.active=prod",
				"app.fcm.enabled=false"
			)
			.run(context -> assertThat(context).doesNotHaveBean(FakeFcmClient.class));
	}

	@Test
	@DisplayName("prod profile에서 enabled=true인데 credentials-path가 blank이면 fail-fast 처리한다")
	void prodEnabledWithBlankCredentialsPathFailsFast() {
		contextRunner
			.withPropertyValues(
				"spring.profiles.active=prod",
				"app.fcm.enabled=true",
				"app.fcm.credentials-path="
			)
			.run(context -> {
				assertThat(context).hasFailed();
				assertThat(context.getStartupFailure())
					.hasRootCauseMessage("FCM credentials path is required when app.fcm.enabled=true.");
			});
	}

	@Test
	@DisplayName("dev profile에서 enabled=true인데 credentials-path가 blank이면 fail-fast 처리하고 FakeFcmClient를 쓰지 않는다")
	void devEnabledWithBlankCredentialsPathFailsFastWithoutFakeClient() {
		contextRunner
			.withPropertyValues(
				"spring.profiles.active=dev",
				"app.fcm.enabled=true",
				"app.fcm.credentials-path="
			)
			.run(context -> {
				assertThat(context).hasFailed();
				assertThat(context.getStartupFailure())
					.hasRootCauseMessage("FCM credentials path is required when app.fcm.enabled=true.");
			});
	}

	@Test
	@DisplayName("FakeFcmClient bean method excludes prod profile")
	void fakeClientBeanMethodExcludesProdProfile() throws NoSuchMethodException {
		Method method = FcmConfig.class.getDeclaredMethod("fakeFcmClient");

		Profile profile = method.getAnnotation(Profile.class);

		assertThat(profile).isNotNull();
		assertThat(profile.value()).containsExactly("(local | test) & !dev & !prod");
	}
}
