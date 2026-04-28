# Spring Security 기본 설정 + CORS 정책 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 외부 클라이언트(태블릿, AI Agent, 로봇 제어 PC)가 백엔드 REST API를 호출할 수 있도록 Spring Security 6 기반의 최소 보안 골격과 CORS 정책을 적용한다. 인증 로직 자체(JWT/세션 등)는 후속 티켓에서 다루며, 본 작업은 "공개 경로 / 보호 경로 분리 + CORS + 인증 실패 시 통일된 JSON 응답" 까지만 책임진다.

**Architecture:**
- `SecurityFilterChain` 한 개로 stateless REST 보안 정책 적용. CSRF/formLogin/httpBasic 모두 비활성, 세션 STATELESS.
- 공개 경로(`app.security.public-paths`)와 CORS 정책(`app.cors.*`)을 `@ConfigurationProperties` 로 yml 에서 주입받아 환경별로 분기.
- 인증/인가 실패 시 기존 `ApiResponse` 포맷으로 JSON 응답하도록 `AuthenticationEntryPoint` / `AccessDeniedHandler` 구현체를 등록.

**Tech Stack:**
- Spring Boot 3.4.4 / Spring Security 6.4 (lambda DSL)
- `org.springframework.boot:spring-boot-starter-security`
- `org.springframework.security:spring-security-test` (테스트)
- 기존: Spring Web, Jackson, Lombok, JUnit 5 + MockMvc

**JIRA Ticket:** `S14P31A208-XX` (실제 티켓 번호로 교체 후 커밋)

**Branch:** `feature/S14P31A208-XX-spring-security-cors` (현재 작업이 `dev-be` 위에서 시작된다고 가정)

---

## 파일 구조

### 신규 생성
| Path | 책임 |
|------|------|
| `Backend/src/main/java/com/example/project/common/config/SecurityProperties.java` | `app.security.public-paths` 바인딩 record |
| `Backend/src/main/java/com/example/project/common/config/CorsProperties.java` | `app.cors.*` 바인딩 record |
| `Backend/src/main/java/com/example/project/common/config/CorsConfig.java` | `CorsConfigurationSource` 빈 정의 |
| `Backend/src/main/java/com/example/project/common/config/SecurityConfig.java` | `SecurityFilterChain` 빈 정의 |
| `Backend/src/main/java/com/example/project/common/config/JsonAuthenticationEntryPoint.java` | 401 → `ApiResponse` JSON |
| `Backend/src/main/java/com/example/project/common/config/JsonAccessDeniedHandler.java` | 403 → `ApiResponse` JSON |
| `Backend/src/main/java/com/example/project/common/exception/SecurityErrorCode.java` | `ErrorCode` 구현 enum (UNAUTHORIZED, FORBIDDEN) |
| `Backend/src/test/java/com/example/project/common/config/SecurityTestController.java` | 테스트 전용 `/test/public`, `/test/protected` |
| `Backend/src/test/java/com/example/project/common/config/SecurityConfigTest.java` | 공개/보호 경로 + 401 응답 포맷 검증 |
| `Backend/src/test/java/com/example/project/common/config/CorsConfigTest.java` | preflight + 허용/차단 origin 검증 |

### 수정
| Path | 변경 내용 |
|------|----------|
| `Backend/build.gradle.kts` | `spring-boot-starter-security`, `spring-security-test` 추가 |
| `Backend/src/main/resources/application.yml` | `app.security`, `app.cors` 기본값 |
| `Backend/src/main/resources/application-local.yml` | 로컬 origin 추가 |
| `Backend/src/main/resources/application-test.yml` | 테스트용 public-paths / origins |

---

## Task 1: Spring Security 의존성 추가

**Files:**
- Modify: `Backend/build.gradle.kts`

- [ ] **Step 1: build.gradle.kts 의존성 블록에 보안 starter 추가**

`Backend/build.gradle.kts` 의 `dependencies { ... }` 블록을 다음과 같이 변경한다.

```kotlin
dependencies {
	// Spring Boot Starters
	implementation("org.springframework.boot:spring-boot-starter-web")
	implementation("org.springframework.boot:spring-boot-starter-data-jpa")
	implementation("org.springframework.boot:spring-boot-starter-data-redis")
	implementation("org.springframework.boot:spring-boot-starter-validation")
	implementation("org.springframework.boot:spring-boot-starter-security")

	// Database
	runtimeOnly("org.postgresql:postgresql")

	// Lombok
	compileOnly("org.projectlombok:lombok")
	annotationProcessor("org.projectlombok:lombok")

	// Test
	testImplementation("org.springframework.boot:spring-boot-starter-test")
	testImplementation("org.springframework.security:spring-security-test")
	testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}
```

- [ ] **Step 2: 의존성 해결 확인**

`Backend` 디렉터리에서 실행:

```bash
./gradlew dependencies --configuration runtimeClasspath | grep spring-security
```

기대: `org.springframework.security:spring-security-core`, `spring-security-config`, `spring-security-web` 가 트리에 등장.

- [ ] **Step 3: 기존 테스트 회귀 확인 (`ProjectApplicationTest` 깨지는지 체크)**

```bash
./gradlew test
```

기대: Spring Security 가 추가되면 기본적으로 모든 엔드포인트에 인증이 걸린다. 이 시점에는 컨트롤러가 없으므로 `ProjectApplicationTest.contextLoads` 만 실행되어 통과해야 한다. 만약 실패한다면 다음 Task 의 SecurityConfig 가 들어간 후 다시 통과시킨다.

- [ ] **Step 4: 변경 사항 스테이징 (커밋은 사용자가 직접)**

스테이징할 파일:
- `Backend/build.gradle.kts`

권장 커밋 메시지:

```
➕ deps: Spring Security starter 추가

- spring-boot-starter-security 의존성 추가
- spring-security-test 테스트 의존성 추가

Ref: #S14P31A208-XX
```

---

## Task 2: SecurityErrorCode + 인증 실패 응답 핸들러

**Files:**
- Create: `Backend/src/main/java/com/example/project/common/exception/SecurityErrorCode.java`
- Create: `Backend/src/main/java/com/example/project/common/config/JsonAuthenticationEntryPoint.java`
- Create: `Backend/src/main/java/com/example/project/common/config/JsonAccessDeniedHandler.java`

- [ ] **Step 1: SecurityErrorCode enum 작성**

`Backend/src/main/java/com/example/project/common/exception/SecurityErrorCode.java`:

```java
package com.example.project.common.exception;

import lombok.Getter;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;

@Getter
@RequiredArgsConstructor
public enum SecurityErrorCode implements ErrorCode {

	UNAUTHORIZED(HttpStatus.UNAUTHORIZED, "인증이 필요합니다."),
	FORBIDDEN(HttpStatus.FORBIDDEN, "접근 권한이 없습니다.");

	private final HttpStatus httpStatus;
	private final String message;
}
```

- [ ] **Step 2: JsonAuthenticationEntryPoint 작성**

`Backend/src/main/java/com/example/project/common/config/JsonAuthenticationEntryPoint.java`:

```java
package com.example.project.common.config;

import com.example.project.common.exception.SecurityErrorCode;
import com.example.project.common.response.ApiResponse;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.MediaType;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

@Slf4j
@Component
@RequiredArgsConstructor
public class JsonAuthenticationEntryPoint implements AuthenticationEntryPoint {

	private final ObjectMapper objectMapper;

	@Override
	public void commence(HttpServletRequest request, HttpServletResponse response,
		AuthenticationException authException) throws IOException {
		log.warn("Authentication failed: uri={}, reason={}", request.getRequestURI(), authException.getMessage());

		SecurityErrorCode errorCode = SecurityErrorCode.UNAUTHORIZED;
		response.setStatus(errorCode.getHttpStatus().value());
		response.setContentType(MediaType.APPLICATION_JSON_VALUE);
		response.setCharacterEncoding(StandardCharsets.UTF_8.name());
		objectMapper.writeValue(
			response.getWriter(),
			ApiResponse.error(errorCode.getHttpStatus().value(), errorCode.getMessage())
		);
	}
}
```

- [ ] **Step 3: JsonAccessDeniedHandler 작성**

`Backend/src/main/java/com/example/project/common/config/JsonAccessDeniedHandler.java`:

```java
package com.example.project.common.config;

import com.example.project.common.exception.SecurityErrorCode;
import com.example.project.common.response.ApiResponse;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.MediaType;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.web.access.AccessDeniedHandler;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

@Slf4j
@Component
@RequiredArgsConstructor
public class JsonAccessDeniedHandler implements AccessDeniedHandler {

	private final ObjectMapper objectMapper;

	@Override
	public void handle(HttpServletRequest request, HttpServletResponse response,
		AccessDeniedException accessDeniedException) throws IOException {
		log.warn("Access denied: uri={}, reason={}", request.getRequestURI(), accessDeniedException.getMessage());

		SecurityErrorCode errorCode = SecurityErrorCode.FORBIDDEN;
		response.setStatus(errorCode.getHttpStatus().value());
		response.setContentType(MediaType.APPLICATION_JSON_VALUE);
		response.setCharacterEncoding(StandardCharsets.UTF_8.name());
		objectMapper.writeValue(
			response.getWriter(),
			ApiResponse.error(errorCode.getHttpStatus().value(), errorCode.getMessage())
		);
	}
}
```

- [ ] **Step 4: 컴파일 확인**

```bash
./gradlew compileJava
```

기대: BUILD SUCCESSFUL.

- [ ] **Step 5: 변경 사항 스테이징 (커밋은 사용자가 직접)**

```
✨ feat: 인증/인가 실패 JSON 응답 핸들러 추가

- SecurityErrorCode enum 추가 (UNAUTHORIZED, FORBIDDEN)
- JsonAuthenticationEntryPoint: 401 시 ApiResponse JSON 반환
- JsonAccessDeniedHandler: 403 시 ApiResponse JSON 반환

Ref: #S14P31A208-XX
```

---

## Task 3: SecurityProperties / CorsProperties 작성

**Files:**
- Create: `Backend/src/main/java/com/example/project/common/config/SecurityProperties.java`
- Create: `Backend/src/main/java/com/example/project/common/config/CorsProperties.java`

- [ ] **Step 1: SecurityProperties 작성**

`Backend/src/main/java/com/example/project/common/config/SecurityProperties.java`:

```java
package com.example.project.common.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

import java.util.List;

@ConfigurationProperties(prefix = "app.security")
public record SecurityProperties(
	List<String> publicPaths
) {

	public SecurityProperties {
		publicPaths = publicPaths == null ? List.of() : List.copyOf(publicPaths);
	}
}
```

- [ ] **Step 2: CorsProperties 작성**

`Backend/src/main/java/com/example/project/common/config/CorsProperties.java`:

```java
package com.example.project.common.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

import java.util.List;

@ConfigurationProperties(prefix = "app.cors")
public record CorsProperties(
	List<String> allowedOrigins,
	List<String> allowedMethods,
	List<String> allowedHeaders,
	List<String> exposedHeaders,
	boolean allowCredentials,
	long maxAge
) {

	public CorsProperties {
		allowedOrigins = allowedOrigins == null ? List.of() : List.copyOf(allowedOrigins);
		allowedMethods = allowedMethods == null ? List.of() : List.copyOf(allowedMethods);
		allowedHeaders = allowedHeaders == null ? List.of() : List.copyOf(allowedHeaders);
		exposedHeaders = exposedHeaders == null ? List.of() : List.copyOf(exposedHeaders);
	}
}
```

- [ ] **Step 3: 컴파일 확인**

```bash
./gradlew compileJava
```

기대: BUILD SUCCESSFUL.

- [ ] **Step 4: 변경 사항 스테이징 (커밋은 사용자가 직접)**

```
✨ feat: 보안/CORS 설정용 ConfigurationProperties 추가

- SecurityProperties: app.security.public-paths 바인딩
- CorsProperties: app.cors.* 바인딩 (origin/method/header/credentials/maxAge)

Ref: #S14P31A208-XX
```

---

## Task 4: CORS 설정 빈 (`CorsConfig`)

**Files:**
- Create: `Backend/src/main/java/com/example/project/common/config/CorsConfig.java`

- [ ] **Step 1: CorsConfig 작성**

`Backend/src/main/java/com/example/project/common/config/CorsConfig.java`:

```java
package com.example.project.common.config;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
@EnableConfigurationProperties(CorsProperties.class)
public class CorsConfig {

	@Bean
	public CorsConfigurationSource corsConfigurationSource(CorsProperties properties) {
		CorsConfiguration configuration = new CorsConfiguration();
		configuration.setAllowedOrigins(properties.allowedOrigins());
		configuration.setAllowedMethods(properties.allowedMethods());
		configuration.setAllowedHeaders(properties.allowedHeaders());
		configuration.setExposedHeaders(properties.exposedHeaders());
		configuration.setAllowCredentials(properties.allowCredentials());
		configuration.setMaxAge(properties.maxAge());

		UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
		source.registerCorsConfiguration("/**", configuration);
		return source;
	}
}
```

- [ ] **Step 2: 컴파일 확인**

```bash
./gradlew compileJava
```

기대: BUILD SUCCESSFUL.

- [ ] **Step 3: 변경 사항 스테이징 (커밋은 사용자가 직접)**

```
✨ feat: 전역 CORS 설정 빈 추가

- CorsProperties 기반 CorsConfigurationSource 빈 등록
- /** 경로에 동일 정책 적용

Ref: #S14P31A208-XX
```

---

## Task 5: SecurityFilterChain 구성

**Files:**
- Create: `Backend/src/main/java/com/example/project/common/config/SecurityConfig.java`

- [ ] **Step 1: SecurityConfig 작성**

`Backend/src/main/java/com/example/project/common/config/SecurityConfig.java`:

```java
package com.example.project.common.config;

import lombok.RequiredArgsConstructor;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfigurationSource;

@Configuration
@RequiredArgsConstructor
@EnableConfigurationProperties(SecurityProperties.class)
public class SecurityConfig {

	private final SecurityProperties securityProperties;
	private final CorsConfigurationSource corsConfigurationSource;
	private final JsonAuthenticationEntryPoint authenticationEntryPoint;
	private final JsonAccessDeniedHandler accessDeniedHandler;

	@Bean
	public SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
		String[] publicPaths = securityProperties.publicPaths().toArray(String[]::new);

		http
			.cors(cors -> cors.configurationSource(corsConfigurationSource))
			.csrf(AbstractHttpConfigurer::disable)
			.formLogin(AbstractHttpConfigurer::disable)
			.httpBasic(AbstractHttpConfigurer::disable)
			.logout(AbstractHttpConfigurer::disable)
			.sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
			.authorizeHttpRequests(auth -> {
				if (publicPaths.length > 0) {
					auth.requestMatchers(publicPaths).permitAll();
				}
				auth.anyRequest().authenticated();
			})
			.exceptionHandling(handling -> handling
				.authenticationEntryPoint(authenticationEntryPoint)
				.accessDeniedHandler(accessDeniedHandler)
			);

		return http.build();
	}
}
```

- [ ] **Step 2: 컴파일 확인**

```bash
./gradlew compileJava
```

기대: BUILD SUCCESSFUL.

- [ ] **Step 3: 변경 사항 스테이징 (커밋은 사용자가 직접)**

```
✨ feat: SecurityFilterChain 기본 설정 추가

- stateless REST 정책 (CSRF/formLogin/httpBasic/logout 비활성)
- app.security.public-paths 화이트리스트 + anyRequest authenticated
- CORS / 인증 실패 / 인가 실패 핸들러 연결

Ref: #S14P31A208-XX
```

---

## Task 6: 환경별 yml 설정

**Files:**
- Modify: `Backend/src/main/resources/application.yml`
- Modify: `Backend/src/main/resources/application-local.yml`
- Modify: `Backend/src/main/resources/application-test.yml`

- [ ] **Step 1: `application.yml` 에 보안/CORS 기본값 추가**

`Backend/src/main/resources/application.yml` 전체 내용을 다음으로 교체:

```yaml
spring:
  profiles:
    active: local

  jpa:
    hibernate:
      ddl-auto: none
    open-in-view: false
    properties:
      hibernate:
        format_sql: true
        default_batch_fetch_size: 100

server:
  port: 8080

app:
  security:
    public-paths:
      - /error
      - /actuator/health
      - /actuator/health/**
  cors:
    allowed-origins: []
    allowed-methods:
      - GET
      - POST
      - PUT
      - PATCH
      - DELETE
      - OPTIONS
    allowed-headers:
      - "*"
    exposed-headers: []
    allow-credentials: true
    max-age: 3600
```

- [ ] **Step 2: `application-local.yml` 에 로컬 origin 추가**

`Backend/src/main/resources/application-local.yml` 끝에 다음 블록 추가:

```yaml
app:
  cors:
    allowed-origins:
      - http://localhost:3000
      - http://localhost:5173
```

최종 파일 모양 (전체):

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/project
    username: postgres
    password: postgres
    driver-class-name: org.postgresql.Driver

  jpa:
    hibernate:
      ddl-auto: update
    show-sql: true

  data:
    redis:
      host: localhost
      port: 6379

logging:
  level:
    org.hibernate.SQL: debug
    org.hibernate.type.descriptor.sql.BasicBinder: trace

app:
  cors:
    allowed-origins:
      - http://localhost:3000
      - http://localhost:5173
```

- [ ] **Step 3: `application-test.yml` 에 테스트용 public-paths 와 origin 추가**

`Backend/src/main/resources/application-test.yml` 전체를 교체:

```yaml
spring:
  autoconfigure:
    exclude:
      - org.springframework.boot.autoconfigure.orm.jpa.HibernateJpaAutoConfiguration
      - org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration
      - org.springframework.boot.autoconfigure.data.redis.RedisAutoConfiguration

app:
  security:
    public-paths:
      - /error
      - /test/public
  cors:
    allowed-origins:
      - http://localhost:3000
    allowed-methods:
      - GET
      - POST
      - PUT
      - PATCH
      - DELETE
      - OPTIONS
    allowed-headers:
      - "*"
    exposed-headers: []
    allow-credentials: true
    max-age: 3600
```

- [ ] **Step 4: 변경 사항 스테이징 (커밋은 사용자가 직접)**

```
🔧 config: 환경별 보안/CORS 프로퍼티 정의

- application.yml: 운영 기본 public-paths, CORS 메서드/헤더/credentials 기본값
- application-local.yml: localhost:3000, 5173 origin 허용
- application-test.yml: 테스트 전용 /test/public 화이트리스트

Ref: #S14P31A208-XX
```

---

## Task 7: 테스트 전용 컨트롤러 추가

**Files:**
- Create: `Backend/src/test/java/com/example/project/common/config/SecurityTestController.java`

- [ ] **Step 1: SecurityTestController 작성 (test 프로파일에서만 활성화)**

`Backend/src/test/java/com/example/project/common/config/SecurityTestController.java`:

```java
package com.example.project.common.config;

import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@Profile("test")
@RestController
@RequestMapping("/test")
public class SecurityTestController {

	@GetMapping("/public")
	public String publicEndpoint() {
		return "public";
	}

	@GetMapping("/protected")
	public String protectedEndpoint() {
		return "protected";
	}
}
```

- [ ] **Step 2: 테스트 컴파일 확인**

```bash
./gradlew compileTestJava
```

기대: BUILD SUCCESSFUL.

> 참고: 본 컨트롤러는 `@Profile("test")` 로 등록되어 운영 빌드에는 포함되지 않는다 (`src/test` 경로이므로 main jar 에도 포함되지 않음).

---

## Task 8: SecurityConfig 통합 테스트

**Files:**
- Create: `Backend/src/test/java/com/example/project/common/config/SecurityConfigTest.java`

- [ ] **Step 1: 실패 테스트 작성**

`Backend/src/test/java/com/example/project/common/config/SecurityConfigTest.java`:

```java
package com.example.project.common.config;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@ActiveProfiles("test")
class SecurityConfigTest {

	private MockMvc mockMvc;

	@Autowired
	void setUp(WebApplicationContext context) {
		this.mockMvc = MockMvcBuilders
			.webAppContextSetup(context)
			.apply(springSecurity())
			.build();
	}

	@Test
	@DisplayName("공개 경로는 인증 없이 200 을 반환한다")
	void publicPathIsAccessibleWithoutAuth() throws Exception {
		mockMvc.perform(get("/test/public"))
			.andExpect(status().isOk())
			.andExpect(content().string("public"));
	}

	@Test
	@DisplayName("보호 경로는 인증 없이 호출 시 401 ApiResponse JSON 을 반환한다")
	void protectedPathReturnsUnauthorizedJson() throws Exception {
		mockMvc.perform(get("/test/protected"))
			.andExpect(status().isUnauthorized())
			.andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
			.andExpect(jsonPath("$.status").value(401))
			.andExpect(jsonPath("$.message").value("인증이 필요합니다."))
			.andExpect(jsonPath("$.data").doesNotExist());
	}

	@Test
	@DisplayName("정의되지 않은 경로도 인증 미수행 시 401 을 반환한다")
	void unknownPathRequiresAuthentication() throws Exception {
		mockMvc.perform(get("/some/random/api"))
			.andExpect(status().isUnauthorized())
			.andExpect(jsonPath("$.status").value(401));
	}
}
```

- [ ] **Step 2: 테스트 실행하여 통과 확인**

```bash
./gradlew test --tests "com.example.project.common.config.SecurityConfigTest"
```

기대: 3 개 테스트 모두 PASS.

> 만약 `protectedPathReturnsUnauthorizedJson` 이 `text/html` 또는 빈 응답으로 실패하면, `JsonAuthenticationEntryPoint` 가 `SecurityFilterChain.exceptionHandling` 에 정상 등록됐는지, 그리고 `ObjectMapper` 빈 주입이 되는지(JSON write 가 호출되는지) 확인한다.

- [ ] **Step 3: 변경 사항 스테이징 (커밋은 사용자가 직접)**

```
✅ test: 공개/보호 경로 및 401 응답 포맷 검증

- /test/public 인증 없이 200
- /test/protected 인증 없이 401 + ApiResponse JSON
- 미정의 경로도 401 으로 차단됨을 확인

Ref: #S14P31A208-XX
```

---

## Task 9: CORS 통합 테스트

**Files:**
- Create: `Backend/src/test/java/com/example/project/common/config/CorsConfigTest.java`

- [ ] **Step 1: 실패 테스트 작성**

`Backend/src/test/java/com/example/project/common/config/CorsConfigTest.java`:

```java
package com.example.project.common.config;

import org.hamcrest.Matchers;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@ActiveProfiles("test")
class CorsConfigTest {

	private MockMvc mockMvc;

	@Autowired
	void setUp(WebApplicationContext context) {
		this.mockMvc = MockMvcBuilders
			.webAppContextSetup(context)
			.apply(springSecurity())
			.build();
	}

	@Test
	@DisplayName("허용된 origin 의 preflight 는 CORS 헤더를 정상 반환한다")
	void preflightFromAllowedOriginReturnsCorsHeaders() throws Exception {
		mockMvc.perform(options("/test/public")
				.header("Origin", "http://localhost:3000")
				.header("Access-Control-Request-Method", "GET"))
			.andExpect(status().isOk())
			.andExpect(header().string("Access-Control-Allow-Origin", "http://localhost:3000"))
			.andExpect(header().string("Access-Control-Allow-Methods", Matchers.containsString("GET")))
			.andExpect(header().string("Access-Control-Allow-Credentials", "true"));
	}

	@Test
	@DisplayName("허용되지 않은 origin 의 preflight 는 CORS 헤더 없이 차단된다")
	void preflightFromDisallowedOriginIsRejected() throws Exception {
		mockMvc.perform(options("/test/public")
				.header("Origin", "http://evil.example.com")
				.header("Access-Control-Request-Method", "GET"))
			.andExpect(status().isForbidden())
			.andExpect(header().doesNotExist("Access-Control-Allow-Origin"));
	}

	@Test
	@DisplayName("실제 요청도 허용된 origin 이면 Access-Control-Allow-Origin 이 응답에 포함된다")
	void simpleRequestFromAllowedOriginIncludesCorsHeader() throws Exception {
		mockMvc.perform(get("/test/public")
				.header("Origin", "http://localhost:3000"))
			.andExpect(status().isOk())
			.andExpect(header().string("Access-Control-Allow-Origin", "http://localhost:3000"));
	}
}
```

- [ ] **Step 2: 테스트 실행하여 통과 확인**

```bash
./gradlew test --tests "com.example.project.common.config.CorsConfigTest"
```

기대: 3 개 테스트 모두 PASS.

> 참고: Spring 의 `CorsFilter` 는 허용되지 않은 origin 의 preflight 에 대해 403 을 반환하며 `Access-Control-Allow-Origin` 헤더를 설정하지 않는다. MockMvc 환경에서도 동일하게 동작한다.

- [ ] **Step 3: 변경 사항 스테이징 (커밋은 사용자가 직접)**

```
✅ test: CORS preflight 및 simple request 동작 검증

- 허용 origin preflight: 200 + Allow-Origin/Methods/Credentials 헤더
- 차단 origin preflight: 403 + Allow-Origin 헤더 부재
- 허용 origin GET 응답에 Allow-Origin 헤더 포함

Ref: #S14P31A208-XX
```

---

## Task 10: 전체 회귀 테스트 + 로컬 스모크

**Files:** (코드 변경 없음)

- [ ] **Step 1: 전체 테스트 실행**

```bash
./gradlew clean test
```

기대: 모든 테스트 PASS — `ProjectApplicationTest`, `SecurityConfigTest`, `CorsConfigTest`.

- [ ] **Step 2: 애플리케이션 부팅 (선택)**

PostgreSQL/Redis 가 로컬에 떠 있다면:

```bash
./gradlew bootRun
```

기대: 시작 로그에 `Using generated security password` 가 더 이상 노출되지 않는다 (커스텀 SecurityFilterChain 등록 시 기본 사용자 자동 생성이 비활성됨).

- [ ] **Step 3: 외부 동작 확인 (선택)**

다른 터미널에서:

```bash
# 보호 경로 - 401 + JSON 본문
curl -i http://localhost:8080/api/anything

# 헬스 - 200 (actuator 의존성이 추가되어 있을 때만)
curl -i http://localhost:8080/actuator/health

# 허용 origin preflight
curl -i -X OPTIONS http://localhost:8080/api/anything \
  -H "Origin: http://localhost:3000" \
  -H "Access-Control-Request-Method: GET"
```

기대:
- `/api/anything` → `HTTP/1.1 401`, body 가 `{"status":401,"message":"인증이 필요합니다.","data":null}`.
- preflight → `Access-Control-Allow-Origin: http://localhost:3000` 헤더 존재.

> actuator 가 아직 없다면 `/actuator/health` 호출은 404 가 되며, 이는 본 작업 범위가 아니다.

---

## Task 11: PR 생성 및 머지

**Files:** (코드 변경 없음)

- [ ] **Step 1: 브랜치 푸시 (사용자 직접 수행)**

```bash
git push -u origin feature/S14P31A208-XX-spring-security-cors
```

- [ ] **Step 2: PR 생성 (사용자 직접 수행)**

베이스 브랜치: `dev-be`. PR 본문 권장 형식:

```
## Summary
- Spring Security 기본 SecurityFilterChain 도입 (stateless REST, CSRF 비활성)
- yml 기반 public-paths 화이트리스트 / 보호 경로 자동 인증 강제
- CorsProperties 기반 전역 CORS 정책 (origin/method/header/credentials/maxAge)
- 인증/인가 실패 시 ApiResponse 포맷의 JSON 응답 통일

## Test plan
- [x] `./gradlew clean test` 모든 테스트 통과
- [x] `/test/public` 인증 없이 200, `/test/protected` 401 JSON
- [x] 허용 origin preflight CORS 헤더 정상, 차단 origin preflight 403
- [ ] (선택) bootRun 후 curl 로 401/preflight 수동 확인
```

- [ ] **Step 2: 리뷰 반영 → 머지**

리뷰 반영 후 `dev-be` 로 머지. 본 작업의 완료 기준은 PR 머지까지이다.

---

## Self-Review 체크리스트 (계획자 확인 결과)

- ✅ **Spring Security 기본 설정 적용** → Task 1 (의존성), Task 5 (SecurityFilterChain).
- ✅ **CORS 허용 origin/method/header 정책 설정** → Task 3 (CorsProperties), Task 4 (CorsConfig), Task 6 (yml).
- ✅ **인증 제외 경로와 보호 경로 구분** → Task 5 의 `requestMatchers(publicPaths).permitAll() + anyRequest().authenticated()`, Task 6 의 yml 화이트리스트.
- ✅ **PR 반영 완료** → Task 11.
- ✅ 401/403 응답 포맷 일관성 → Task 2 의 핸들러 + 기존 `ApiResponse` 재사용.
- ✅ 환경별 분리 → `application.yml` (기본) / `application-local.yml` (로컬 origin) / `application-test.yml` (테스트 화이트리스트).
- ✅ 모든 시그니처 일관성 — `SecurityProperties.publicPaths()`, `CorsProperties.allowedOrigins()` 등 record accessor 호출이 작성된 모든 곳에서 동일.
- ✅ 플레이스홀더 없음 — 모든 Task 에 실제 코드/명령/기대값 명시. JIRA 티켓 번호만 작업 시 교체 필요.