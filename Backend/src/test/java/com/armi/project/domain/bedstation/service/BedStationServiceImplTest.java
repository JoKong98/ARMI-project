package com.armi.project.domain.bedstation.service;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.bedstation.dto.response.BedStationSetupContext;
import com.armi.project.domain.bedstation.entity.BedStation;
import com.armi.project.domain.bedstation.exception.BedStationErrorCode;
import com.armi.project.domain.bedstation.repository.BedStationRepository;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class BedStationServiceImplTest {

	@Mock
	private BedStationRepository bedStationRepository;

	@InjectMocks
	private BedStationServiceImpl bedStationService;

	@Test
	@DisplayName("태블릿에 연결된 병상 스테이션과 환자가 존재하면 컨텍스트를 반환한다")
	void getBedStationContextByTabletId_success() {
		BedStation bedStation = BedStation.create("303", "1");
		bedStation.assignTablet("TAB-001");
		bedStation.assignPatient(1L);
		bedStation.assignRobot("ROB-001");

		when(bedStationRepository.findByTabletId("TAB-001")).thenReturn(Optional.of(bedStation));

		BedStationSetupContext result = bedStationService.getBedStationContextByTabletId("TAB-001");

		assertThat(result.patientId()).isEqualTo(1L);
		assertThat(result.robotId()).isEqualTo("ROB-001");
	}

	@Test
	@DisplayName("로봇이 없어도 컨텍스트를 정상 반환한다")
	void getBedStationContextByTabletId_noRobot_success() {
		BedStation bedStation = BedStation.create("303", "1");
		bedStation.assignTablet("TAB-001");
		bedStation.assignPatient(1L);

		when(bedStationRepository.findByTabletId("TAB-001")).thenReturn(Optional.of(bedStation));

		BedStationSetupContext result = bedStationService.getBedStationContextByTabletId("TAB-001");

		assertThat(result.patientId()).isEqualTo(1L);
		assertThat(result.robotId()).isNull();
	}

	@Test
	@DisplayName("태블릿에 연결된 병상 스테이션이 없으면 BED_STATION_NOT_FOUND 예외가 발생한다")
	void getBedStationContextByTabletId_bedStationNotFound() {
		when(bedStationRepository.findByTabletId("TAB-999")).thenReturn(Optional.empty());

		assertThatThrownBy(() -> bedStationService.getBedStationContextByTabletId("TAB-999"))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(BedStationErrorCode.BED_STATION_NOT_FOUND));
	}

	@Test
	@DisplayName("병상 스테이션에 환자가 배정되지 않으면 PATIENT_MAPPING_NOT_FOUND 예외가 발생한다")
	void getBedStationContextByTabletId_patientNotMapped() {
		BedStation bedStation = BedStation.create("303", "1");
		bedStation.assignTablet("TAB-001");

		when(bedStationRepository.findByTabletId("TAB-001")).thenReturn(Optional.of(bedStation));

		assertThatThrownBy(() -> bedStationService.getBedStationContextByTabletId("TAB-001"))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(BedStationErrorCode.PATIENT_MAPPING_NOT_FOUND));
	}
}
