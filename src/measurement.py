"""Divar saatı vaxtı və pik yaddaş (RSS) ölçməsi üçün kiçik köməkçi.

Nə üçün ayrı modul? Çünki stream, pandas və DuckDB skriptləri eyni ölçmə
qaydasını işlətməlidir. Beləliklə müqayisə ədalətli olur.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Callable, TypeVar

import psutil

ReturnType = TypeVar("ReturnType")


@dataclass(frozen=True)
class MeasurementResult:
    """Bir keçidin vaxt və yaddaş nəticələri."""

    elapsed_seconds: float
    baseline_rss_mb: float
    peak_rss_mb: float


class RssSampler:
    """Ayrı thread-də prosesin RSS dəyərini yoxlayır və ən böyüyünü saxlayır.

    Nə üçün thread? Çünki əsas iş gedərkən yaddaşın pik dəyərini yalnız
    əvvəl və sonra ölçmək kifayət etmir. Qısa aralıqlarla yoxlamaq pik
    istehlakı daha yaxşı təxmin edir.
    """

    def __init__(self, interval_seconds: float = 0.01) -> None:
        self.interval_seconds = interval_seconds
        self.process = psutil.Process()
        self.stop_event = threading.Event()
        self.baseline_bytes = 0
        self.peak_bytes = 0
        self.sampler_thread: threading.Thread | None = None

    def __enter__(self) -> "RssSampler":
        self.baseline_bytes = self.process.memory_info().rss
        self.peak_bytes = self.baseline_bytes
        self.sampler_thread = threading.Thread(
            target=self._sample_until_stopped,
            daemon=True,
        )
        self.sampler_thread.start()
        return self

    def _sample_until_stopped(self) -> None:
        while not self.stop_event.wait(self.interval_seconds):
            current_rss = self.process.memory_info().rss
            if current_rss > self.peak_bytes:
                self.peak_bytes = current_rss

    def __exit__(self, *exception_information: object) -> None:
        self.stop_event.set()
        if self.sampler_thread is not None:
            self.sampler_thread.join(timeout=2)

        # İş bitdikdən sonra da son dəyəri yoxlayırıq: çox qısa keçidlərdə
        # thread heç vaxt nümunə götürməmiş ola bilər.
        final_rss = self.process.memory_info().rss
        if final_rss > self.peak_bytes:
            self.peak_bytes = final_rss

    @property
    def baseline_mb(self) -> float:
        return self.baseline_bytes / 1_000_000

    @property
    def peak_mb(self) -> float:
        return self.peak_bytes / 1_000_000


def measure_run(
    function_to_run: Callable[[], ReturnType],
) -> tuple[ReturnType, MeasurementResult]:
    """Funksiyanı bir dəfə işə salır və vaxt/RSS nəticələrini qaytarır."""

    with RssSampler() as sampler:
        started_at = time.perf_counter()
        function_result = function_to_run()
        elapsed_seconds = time.perf_counter() - started_at

    measurement = MeasurementResult(
        elapsed_seconds=elapsed_seconds,
        baseline_rss_mb=sampler.baseline_mb,
        peak_rss_mb=sampler.peak_mb,
    )
    return function_result, measurement
