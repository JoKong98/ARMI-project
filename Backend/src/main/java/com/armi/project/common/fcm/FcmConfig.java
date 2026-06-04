package com.armi.project.common.fcm;

import java.io.FileInputStream;
import java.io.IOException;

import org.springframework.boot.autoconfigure.condition.ConditionalOnMissingBean;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

import com.google.auth.oauth2.GoogleCredentials;
import com.google.firebase.FirebaseApp;
import com.google.firebase.FirebaseOptions;
import com.google.firebase.messaging.FirebaseMessaging;

@Configuration
@EnableConfigurationProperties(FcmProperties.class)
public class FcmConfig {

	private static final String FIREBASE_APP_NAME = "armi-fcm";

	@Bean
	@ConditionalOnMissingBean(FcmClient.class)
	@ConditionalOnProperty(prefix = "app.fcm", name = "enabled", havingValue = "false", matchIfMissing = true)
	FcmClient disabledFcmClient() {
		return new DisabledFcmClient();
	}

	@Bean
	@Profile("(local | test) & !dev & !prod")
	@ConditionalOnMissingBean(FcmClient.class)
	@ConditionalOnProperty(prefix = "app.fcm", name = "enabled", havingValue = "true")
	FcmClient fakeFcmClient() {
		return new FakeFcmClient();
	}

	@Bean
	@Profile("(dev | prod) & !local & !test")
	@ConditionalOnMissingBean(FcmClient.class)
	@ConditionalOnProperty(prefix = "app.fcm", name = "enabled", havingValue = "true")
	FcmClient firebaseAdminFcmClient(FcmProperties properties) {
		validateCredentialsPath(properties);
		return new FirebaseAdminFcmClient(firebaseMessaging(properties));
	}

	private void validateCredentialsPath(FcmProperties properties) {
		if (!properties.hasCredentialsPath()) {
			throw new IllegalStateException("FCM credentials path is required when app.fcm.enabled=true.");
		}
	}

	private FirebaseMessaging firebaseMessaging(FcmProperties properties) {
		FirebaseApp app = getOrCreateFirebaseApp(properties);
		return FirebaseMessaging.getInstance(app);
	}

	private FirebaseApp getOrCreateFirebaseApp(FcmProperties properties) {
		try {
			return FirebaseApp.getInstance(FIREBASE_APP_NAME);
		} catch (IllegalStateException ignored) {
			return initializeFirebaseApp(properties);
		}
	}

	private FirebaseApp initializeFirebaseApp(FcmProperties properties) {
		try (FileInputStream serviceAccount = new FileInputStream(properties.credentialsPath())) {
			FirebaseOptions options = FirebaseOptions.builder()
				.setCredentials(GoogleCredentials.fromStream(serviceAccount))
				.build();
			return FirebaseApp.initializeApp(options, FIREBASE_APP_NAME);
		} catch (IOException e) {
			throw new IllegalStateException("FCM credentials file cannot be opened.", e);
		}
	}
}
