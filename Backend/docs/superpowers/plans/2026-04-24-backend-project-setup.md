# Backend 프로젝트 기초 세팅 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Spring Boot 4 + Java 21 기반 백엔드 프로젝트를 CLAUDE.md 아키텍처 원칙에 맞게 초기 세팅한다.

**Architecture:** Gradle 멀티모듈이 아닌 단일 모듈 구조. CLAUDE.md에 정의된 패키지 구조(common, domain)를 따르며, Controller → Facade → Service → Repository 계층 구조를 준수한다.

**Tech Stack:** Java 21, Spring Boot 4, Spring Data JPA, PostgreSQL 16, Redis 7.4, Gradle (Kotlin DSL)

---

## File Structure

```
Backend/
├── build.gradle.kts
├── settings.gradle.kts
├── .gitignore
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
├── gradlew.bat
└── src/
    ├── main/
    │   ├── java/
    │   │   └── com/example/project/
    │   │       ├── ProjectApplication.java
    │   │       └── common/
    │   │           ├── config/
    │   │           ├── exception/
    │   │           ├── response/
    │   │           └── util/
    │   └── resources/
    │       ├── application.yml
    │       └── application-local.yml
    └── test/
        └── java/
            └── com/example/project/
                └── ProjectApplicationTest.java
```

---

### Task 1: Gradle 프로젝트 초기화

**Files:**
- Create: `Backend/build.gradle.kts`
- Create: `Backend/settings.gradle.kts`
- Create: `Backend/.gitignore`

- [ ] **Step 1: Backend 디렉토리 생성 및 Gradle Wrapper 초기화**

```bash
mkdir -p Backend
cd Backend
gradle init --type basic --dsl kotlin
```

> Gradle이 설치되어 있지 않으면 Spring Initializr 또는 수동 생성으로 대체.

- [ ] **Step 2: settings.gradle.kts 작성**

```kotlin
rootProject.name = "project"
```

- [ ] **Step 3: build.gradle.kts 작성**

```kotlin
plugins {
    java
    id("org.springframework.boot") version "3.4.4"
    id("io.spring.dependency-management") version "1.1.7"
}

group = "com.example"
version = "0.0.1-SNAPSHOT"

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

configurations {
    compileOnly {
        extendsFrom(configurations.annotationProcessor.get())
    }
}

repositories {
    mavenCentral()
}

dependencies {
    // Spring Boot Starters
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.boot:spring-boot-starter-validation")

    // Database
    runtimeOnly("org.postgresql:postgresql")

    // Lombok
    compileOnly("org.projectlombok:lombok")
    annotationProcessor("org.projectlombok:lombok")

    // Test
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test> {
    useJUnitPlatform()
}
```

> **참고:** Spring Boot 4가 아직 GA가 아닐 경우 최신 안정 버전(3.4.x)을 사용. 추후 Spring Boot 4 GA 출시 시 버전만 변경하면 됨.

- [ ] **Step 4: .gitignore 작성**

```
# Gradle
.gradle/
build/
!gradle/wrapper/gradle-wrapper.jar

# IDE
.idea/
*.iml
.vscode/
*.swp

# OS
.DS_Store
Thumbs.db

# Application
*.log
```

- [ ] **Step 5: 커밋**

```bash
git add Backend/build.gradle.kts Backend/settings.gradle.kts Backend/.gitignore
git commit -m "chore: initialize Backend Gradle project with Spring Boot dependencies"
```

---

### Task 2: Gradle Wrapper 생성

**Files:**
- Create: `Backend/gradlew`
- Create: `Backend/gradlew.bat`
- Create: `Backend/gradle/wrapper/gradle-wrapper.jar`
- Create: `Backend/gradle/wrapper/gradle-wrapper.properties`

- [ ] **Step 1: Gradle Wrapper 생성**

```bash
cd Backend
gradle wrapper --gradle-version 8.13
```

> 시스템에 Gradle이 없으면 Spring Initializr에서 생성한 wrapper 파일을 복사하거나, 수동으로 wrapper 파일을 배치.

- [ ] **Step 2: gradlew 실행 권한 확인**

```bash
chmod +x Backend/gradlew
```

- [ ] **Step 3: 빌드 확인**

```bash
cd Backend
./gradlew build
```

Expected: BUILD SUCCESSFUL

- [ ] **Step 4: 커밋**

```bash
git add Backend/gradle Backend/gradlew Backend/gradlew.bat
git commit -m "chore: add Gradle wrapper (8.13)"
```

---

### Task 3: 메인 애플리케이션 클래스 및 패키지 구조 생성

**Files:**
- Create: `Backend/src/main/java/com/example/project/ProjectApplication.java`
- Create: `Backend/src/test/java/com/example/project/ProjectApplicationTest.java`

- [ ] **Step 1: 소스 디렉토리 구조 생성**

```bash
mkdir -p Backend/src/main/java/com/example/project/common/{config,exception,response,util}
mkdir -p Backend/src/main/resources
mkdir -p Backend/src/test/java/com/example/project
```

- [ ] **Step 2: ProjectApplication.java 작성**

```java
package com.example.project;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ProjectApplication {

	public static void main(String[] args) {
		SpringApplication.run(ProjectApplication.class, args);
	}
}
```

- [ ] **Step 3: ProjectApplicationTest.java 작성**

```java
package com.example.project;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ProjectApplicationTest {

	@Test
	void contextLoads() {
	}
}
```

- [ ] **Step 4: 커밋**

```bash
git add Backend/src/
git commit -m "chore: add main application class and package structure"
```

---

### Task 4: application.yml 설정

**Files:**
- Create: `Backend/src/main/resources/application.yml`
- Create: `Backend/src/main/resources/application-local.yml`

- [ ] **Step 1: application.yml 작성**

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
```

- [ ] **Step 2: application-local.yml 작성**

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
```

- [ ] **Step 3: 커밋**

```bash
git add Backend/src/main/resources/
git commit -m "chore: add application.yml with PostgreSQL, Redis, JPA configuration"
```

---

### Task 5: 공통 응답 래퍼 및 예외 처리 구조

**Files:**
- Create: `Backend/src/main/java/com/example/project/common/response/ApiResponse.java`
- Create: `Backend/src/main/java/com/example/project/common/exception/BusinessException.java`
- Create: `Backend/src/main/java/com/example/project/common/exception/ErrorCode.java`
- Create: `Backend/src/main/java/com/example/project/common/exception/GlobalExceptionHandler.java`

- [ ] **Step 1: ErrorCode 인터페이스 작성**

```java
package com.example.project.common.exception;

import org.springframework.http.HttpStatus;

public interface ErrorCode {

	HttpStatus getHttpStatus();

	String getMessage();
}
```

- [ ] **Step 2: BusinessException 작성**

```java
package com.example.project.common.exception;

import lombok.Getter;

@Getter
public class BusinessException extends RuntimeException {

	private final ErrorCode errorCode;

	public BusinessException(ErrorCode errorCode) {
		super(errorCode.getMessage());
		this.errorCode = errorCode;
	}
}
```

- [ ] **Step 3: ApiResponse 작성**

```java
package com.example.project.common.response;

import lombok.AccessLevel;
import lombok.Getter;
import lombok.NoArgsConstructor;

@Getter
@NoArgsConstructor(access = AccessLevel.PRIVATE)
public class ApiResponse<T> {

	private int status;
	private String message;
	private T data;

	private ApiResponse(int status, String message, T data) {
		this.status = status;
		this.message = message;
		this.data = data;
	}

	public static <T> ApiResponse<T> success(T data) {
		return new ApiResponse<>(200, "SUCCESS", data);
	}

	public static <T> ApiResponse<T> success() {
		return new ApiResponse<>(200, "SUCCESS", null);
	}

	public static <T> ApiResponse<T> error(int status, String message) {
		return new ApiResponse<>(status, message, null);
	}
}
```

- [ ] **Step 4: GlobalExceptionHandler 작성**

```java
package com.example.project.common.exception;

import com.example.project.common.response.ApiResponse;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@Slf4j
@RestControllerAdvice
public class GlobalExceptionHandler {

	@ExceptionHandler(BusinessException.class)
	protected ResponseEntity<ApiResponse<Void>> handleBusinessException(BusinessException e) {
		log.warn("BusinessException: {}", e.getMessage());
		ErrorCode errorCode = e.getErrorCode();
		return ResponseEntity
			.status(errorCode.getHttpStatus())
			.body(ApiResponse.error(errorCode.getHttpStatus().value(), errorCode.getMessage()));
	}

	@ExceptionHandler(Exception.class)
	protected ResponseEntity<ApiResponse<Void>> handleException(Exception e) {
		log.error("Unhandled exception", e);
		return ResponseEntity
			.internalServerError()
			.body(ApiResponse.error(500, "서버 내부 오류가 발생했습니다."));
	}
}
```

- [ ] **Step 5: 커밋**

```bash
git add Backend/src/main/java/com/example/project/common/
git commit -m "chore: add common response wrapper and exception handling structure"
```

---

### Task 6: 빌드 및 검증

- [ ] **Step 1: 전체 빌드 확인**

```bash
cd Backend
./gradlew clean build
```

Expected: BUILD SUCCESSFUL

- [ ] **Step 2: 최종 커밋 (필요 시)**

누락된 파일이 있으면 추가 커밋.

---
