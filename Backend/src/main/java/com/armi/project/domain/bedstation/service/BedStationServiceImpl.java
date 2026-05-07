package com.armi.project.domain.bedstation.service;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.bedstation.dto.response.BedStationHomeContext;
import com.armi.project.domain.bedstation.dto.response.BedStationSetupContext;
import com.armi.project.domain.bedstation.entity.BedStation;
import com.armi.project.domain.bedstation.exception.BedStationErrorCode;
import com.armi.project.domain.bedstation.repository.BedStationRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
public class BedStationServiceImpl implements BedStationService {

	private final BedStationRepository bedStationRepository;

	@Override
	@Transactional(readOnly = true)
	public BedStationSetupContext getBedStationContextByTabletId(String tabletId) {
		BedStation bedStation = bedStationRepository.findByTabletId(tabletId)
			.orElseThrow(() -> new BusinessException(BedStationErrorCode.BED_STATION_NOT_FOUND));

		if (bedStation.getPatientId() == null) {
			throw new BusinessException(BedStationErrorCode.PATIENT_MAPPING_NOT_FOUND);
		}

		return new BedStationSetupContext(
			bedStation.getBedStationId(),
			bedStation.getPatientId(),
			bedStation.getRobotId()
		);
	}

	@Override
	@Transactional(readOnly = true)
	public BedStationHomeContext getHomeContextByTabletId(String tabletId) {
		BedStation bedStation = bedStationRepository.findByTabletId(tabletId)
			.orElseThrow(() -> new BusinessException(BedStationErrorCode.BED_STATION_NOT_FOUND));

		if (bedStation.getPatientId() == null) {
			throw new BusinessException(BedStationErrorCode.PATIENT_MAPPING_NOT_FOUND);
		}

		return new BedStationHomeContext(
			bedStation.getBedStationId(),
			bedStation.getRoomCode(),
			bedStation.getBedNumber(),
			bedStation.getPatientId(),
			bedStation.getRobotId()
		);
	}
}
