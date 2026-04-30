package com.armi.project.domain.tablet.service;

import com.armi.project.common.exception.BusinessException;
import com.armi.project.domain.tablet.entity.Tablet;
import com.armi.project.domain.tablet.exception.TabletErrorCode;
import com.armi.project.domain.tablet.repository.TabletRepository;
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
class TabletServiceImplTest {

	@Mock
	private TabletRepository tabletRepository;

	@InjectMocks
	private TabletServiceImpl tabletService;

	@Test
	@DisplayName("ACTIVE 상태 태블릿을 정상 조회한다")
	void getActiveTablet_success() {
		Tablet tablet = Tablet.create("TAB-001", "HW-TAB-001");

		when(tabletRepository.findById("TAB-001")).thenReturn(Optional.of(tablet));

		Tablet result = tabletService.getActiveTablet("TAB-001");

		assertThat(result.getTabletId()).isEqualTo("TAB-001");
	}

	@Test
	@DisplayName("존재하지 않는 태블릿 ID이면 TABLET_NOT_FOUND 예외가 발생한다")
	void getActiveTablet_notFound() {
		when(tabletRepository.findById("TAB-999")).thenReturn(Optional.empty());

		assertThatThrownBy(() -> tabletService.getActiveTablet("TAB-999"))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(TabletErrorCode.TABLET_NOT_FOUND));
	}

	@Test
	@DisplayName("BROKEN 상태 태블릿이면 INACTIVE_TABLET 예외가 발생한다")
	void getActiveTablet_brokenStatus() {
		Tablet tablet = Tablet.create("TAB-001", "HW-TAB-001");
		tablet.markBroken();

		when(tabletRepository.findById("TAB-001")).thenReturn(Optional.of(tablet));

		assertThatThrownBy(() -> tabletService.getActiveTablet("TAB-001"))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(TabletErrorCode.INACTIVE_TABLET));
	}

	@Test
	@DisplayName("LOST 상태 태블릿이면 INACTIVE_TABLET 예외가 발생한다")
	void getActiveTablet_lostStatus() {
		Tablet tablet = Tablet.create("TAB-001", "HW-TAB-001");
		tablet.markLost();

		when(tabletRepository.findById("TAB-001")).thenReturn(Optional.of(tablet));

		assertThatThrownBy(() -> tabletService.getActiveTablet("TAB-001"))
			.isInstanceOf(BusinessException.class)
			.satisfies(ex -> assertThat(((BusinessException) ex).getErrorCode())
				.isEqualTo(TabletErrorCode.INACTIVE_TABLET));
	}
}
