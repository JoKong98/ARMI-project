FROM gradle:8.13-jdk21-alpine AS builder

WORKDIR /workspace

COPY gradle gradle
COPY gradlew gradlew
COPY settings.gradle.kts build.gradle.kts ./
COPY src src

RUN chmod +x gradlew && \
    (./gradlew bootJar --no-daemon -x test || \
     (find /home/gradle/.gradle/caches -name "*.exe" -exec chmod +x {} \; && \
      ./gradlew bootJar --no-daemon -x test))

FROM eclipse-temurin:21-jre-alpine

WORKDIR /app

RUN apk add --no-cache wget

COPY --from=builder /workspace/build/libs/*.jar app.jar

EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
