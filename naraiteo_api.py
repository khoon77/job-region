import os
import time
import requests
import xml.etree.ElementTree as ET

MAX_ATTEMPTS = 5
RETRY_INTERVAL_SECONDS = 10
REQUEST_TIMEOUT = (10, 30)


class APIConnectionError(RuntimeError):
    def __init__(self, endpoint, attempts, last_error):
        self.endpoint = endpoint
        self.attempts = attempts
        self.last_error = last_error
        super().__init__(f"{endpoint} 연결 실패 ({attempts}/{attempts}): {last_error}")


class RegionJobAPI:
    BASE_URL = "http://openapi.mpm.go.kr/openapi/service/RetrievePblinsttEmpmnInfoService"

    def __init__(self):
        self.key = os.getenv("NARAITEO_API_KEY", "").strip()
        if not self.key:
            raise RuntimeError("NARAITEO_API_KEY 환경변수가 필요합니다.")
        self.session = requests.Session()

    def _request(self, endpoint, params):
        transient_errors = (
            requests.exceptions.ConnectTimeout,
            requests.exceptions.ReadTimeout,
            requests.exceptions.ConnectionError,
        )
        last_error = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = self.session.get(
                    f"{self.BASE_URL}/{endpoint}",
                    params={"serviceKey": self.key, **params},
                    timeout=REQUEST_TIMEOUT,
                )
                response.raise_for_status()
                root = ET.fromstring(response.text)
                if root.findtext(".//resultCode") != "00":
                    raise RuntimeError(root.findtext(".//resultMsg") or "API 오류")
                print(f"[CONNECTION] {endpoint} 연결 성공 ({attempt}/{MAX_ATTEMPTS})")
                return [{child.tag: child.text for child in item} for item in root.findall(".//item")]
            except transient_errors as exc:
                last_error = exc
                print(f"[CONNECTION] {endpoint} 연결 실패 ({attempt}/{MAX_ATTEMPTS}): {type(exc).__name__}")
                if attempt < MAX_ATTEMPTS:
                    print(f"[RETRY] {RETRY_INTERVAL_SECONDS}초 후 다시 시도합니다.")
                    time.sleep(RETRY_INTERVAL_SECONDS)
            except requests.exceptions.RequestException as exc:
                raise RuntimeError(f"{endpoint} HTTP 요청 오류: {exc}") from exc
            except ET.ParseError as exc:
                raise RuntimeError(f"{endpoint} XML 파싱 오류: {exc}") from exc
        raise APIConnectionError(endpoint, MAX_ATTEMPTS, last_error)

    def get_job_list(self, page_no=1, num_of_rows=100, job_type="e01"):
        return self._request("getList", {"pageNo": page_no, "numOfRows": num_of_rows, "Instt_se": "g02", "Pblanc_ty": job_type})

    def get_job_detail(self, idx):
        rows = self._request("getItem", {"idx": idx})
        return rows[0] if rows else {}

    def get_job_files(self, idx):
        return self._request("getItemFile", {"idx": idx})

    def get_job_positions(self, idx):
        return self._request("getItemPosition", {"idx": idx})
