package com.armi.project;

import com.armi.project.domain.bedstation.repository.BedStationRepository;
import com.armi.project.domain.tablet.repository.TabletRepository;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest
@ActiveProfiles("test")
class ProjectApplicationTest {

	@MockitoBean
	TabletRepository tabletRepository;

	@MockitoBean
	BedStationRepository bedStationRepository;

	@Test
	void contextLoads() {
	}
}
