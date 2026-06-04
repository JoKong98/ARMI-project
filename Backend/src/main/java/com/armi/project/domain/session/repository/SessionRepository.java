package com.armi.project.domain.session.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;

import com.armi.project.domain.session.entity.Session;

public interface SessionRepository extends JpaRepository<Session, Long> {

	boolean existsByTabletIdAndEndedAtIsNull(String tabletId);

	Optional<Session> findTopByTabletIdAndEndedAtIsNullOrderByStartedAtDesc(String tabletId);

	List<Session> findByEndedAtIsNullOrderByStartedAtAsc();
}
