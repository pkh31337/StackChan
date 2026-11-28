# Windows에서 StackChan 1.6.2 AI 음성 끊김 임시 수정판 설치하기

대상은 **M5Stack StackChan(CoreS3, ESP32-S3, 16MB)**에서 정식 **StackChan-UserDemo 1.6.2**를 사용하고, 음악과 마이크 녹음 재생은 매끄러운데 AI.AGENT 답변만 단어 중간에서 끊기는 경우다. 이 절차는 **커뮤니티 시험판**을 설치한다. 최신 공식 펌웨어에서 증상이 사라졌다면 그 버전을 사용한다. 1.6.2로 내릴 필요는 없다. [M5Stack 공식 제품·복구 안내](https://docs.m5stack.com/en/StackChan/) · [원래 증상과 비교 결과](https://github.com/m5stack/StackChan/issues/54#issuecomment-7233153737)

프로그램은 **Windows PowerShell, Python 3.12, esptool 4.13.0, 아래의 설치 스크립트 하나**다. 본인의 기기에서 순정 앱을 읽어 시험판을 만든다. M5Burner, 컴파일러, 별도 펌웨어 다운로드가 필요 없는 방법이다. 기존 기기에서 나온 80ms 이미지와 생성 결과를 바이트 단위로 대조했고, 두 슬롯 배치의 설치·복원과 쓰기 중단을 모의 플래시에서 확인했다. 이 공개 설치 도구로 두 번째 실물 기기에 설치한 결과는 아직 없다.

## 1. PC 준비

1. Windows 시작 메뉴에서 **PowerShell**을 연다. 아래 명령을 위에서부터 실행한다. 오류가 나면 그 단계에서 멈춘다. `py -3.12 --version`이 Python 3.12.x를 표시하면 다음 단계로 간다. 설치가 필요하면 `winget install --id Python.Python.3.12 -e`를 실행하고 PowerShell을 새로 열거나 Python 공식 사이트의 Windows 설치 프로그램을 사용한다. [Python for Windows](https://www.python.org/downloads/windows/)
2. 다음 블록으로 작업 폴더와 전용 Python 환경을 만든다. 작업 경로는 본인 PC의 로컬 사용자 폴더다. 이후 단계도 같은 PowerShell 창에서 실행한다.

```powershell
$work = Join-Path $env:LOCALAPPDATA 'StackChan-Audio-162'
New-Item -ItemType Directory -Force -Path $work | Out-Null
Set-Location $work
py -3.12 -m venv .venv
$python = Join-Path $work '.venv\Scripts\python.exe'
& $python -m pip install "esptool==4.13.0"
& $python -m esptool version
```

3. 아래 명령은 공개 포크의 특정 커밋에서 **스크립트만 다운로드**한다. 해시가 다르면 다음 단계로 진행하지 않는다. [다운로드할 스크립트 원문](https://github.com/pkh31337/StackChan/blob/67917339d54e48fe5ece6fe6481bdb53c889e1fe/community/audio_trial_162.py)

```powershell
$url = 'https://raw.githubusercontent.com/pkh31337/StackChan/67917339d54e48fe5ece6fe6481bdb53c889e1fe/community/audio_trial_162.py'
Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile .\audio_trial_162.py
$expected = '7348fdca65cc904fcd5d57fcddc8546abfb4848e850e389095a486ce687d2d2c'
if ((Get-FileHash .\audio_trial_162.py -Algorithm SHA256).Hash -ne $expected) { throw 'Script checksum mismatch' }
& $python .\audio_trial_162.py --help
```

## 2. USB 포트 찾기

1. 기기를 평평한 곳에 놓고 **받침대 USB-C 포트**에 데이터 전송 케이블을 연결한다. M5Burner, PuTTY, Arduino 시리얼 모니터 등 COM 포트를 쓰는 창은 닫는다.
2. Windows **장치 관리자 → 포트(COM 및 LPT)**에서 기기를 뺐다가 꽂을 때 나타나는 포트를 찾는다. 아래 `COM7`을 본인의 번호로 바꾼다. `Access is denied`이면 다른 프로그램이 포트를 열었는지 확인한다.
3. 포트가 안 보이거나 `Failed to connect`가 뜨면 기기 아래 microSD 슬롯 옆의 **RST**를 약 3초 누르고, 옆 LED가 녹색이 되면 손을 뗀다. 녹색등이 꺼지면 다운로드 모드다. 포트 번호를 다시 확인한다. [제조사 다운로드 모드 사진](https://docs.m5stack.com/en/StackChan/#download-mode)

```powershell
$port = 'COM7'
$backup = Join-Path $work 'my-device-before-audio-trial'
```

## 3. 내 기기 백업 후 설치

```powershell
& $python .\audio_trial_162.py backup $port $backup
```

- USB를 연결한 채 **`Eligible. Stock 1.6.2 is in ota_0.` 또는 `ota_1.`** 문구를 기다린다. 어느 쪽도 정상이다. 백업 명령은 16MiB 플래시 전체를 읽고 기기에서 계산한 값과 대조한 뒤 재부팅한다.
- 지정한 폴더에 `device-flash.bin`과 `backup.json`이 생긴다. **두 파일을 함께 비공개로 보관한다.** 전체 백업에는 Wi-Fi·기기 설정이 포함될 수 있다. 기존 폴더를 덮어쓰지 않는다. 이후 설치·원복에는 방금 만든 동일한 폴더를 지정한다.
- `not the supported stock`, `Unexpected` 또는 `not stable` 등의 메시지로 종료하면 설치를 중단한다. 버전이 같아 보여도 앱 내용, 파티션 배치, 보호 설정이나 OTA 상태가 다를 수 있다. 정상 부팅을 마치지 않은 경우에는 순정 기동을 마친 뒤 새 폴더에 다시 백업한다.

```powershell
& $python .\audio_trial_162.py install $port $backup
```

도구는 백업 해시, 기기 식별값, 원래 앱과 OTA 상태를 다시 검사한다. 80ms 앱을 **비활성 슬롯에만** 쓰고 읽어 검증한 다음 마지막에 부팅 선택 페이지 하나를 갱신한다. 이전에 비활성 슬롯에 있던 버전은 백업 파일에 보관된다. 성공 시 `Trial selected in ota_…`와 원래 슬롯 이름이 출력되고 기기가 재시작한다. 노출되는 버전은 순정과 같은 1.6.2다. 도구가 확인하는 시험 앱의 SHA-256은 `6393677dcd22405cc5d2e7bda96a18a8ffbc1f8096d63bc714f04b92b1fa724c`다.

## 4. 듣고 비교하기

동일한 Wi-Fi와 같은 AI 음색으로 AI.AGENT를 열고, 예를 들어 “Tell me a short story about a train, in five sentences”를 두 번 요청한다. **첫 소리까지 기다린 시간**과 **말하는 도중 단어가 잘린 횟수**를 따로 기록한다. 호출어 인식, 연결 재시도, 음악·녹음 재생도 확인한다. AI.AGENT에서 새 공식 OTA가 설치되면 그 버전을 먼저 평가한다. 이전 백업으로 새 버전을 덮어쓰지 않는다.

## 5. 순정으로 돌아가기

같은 PC·기기·백업을 사용한다. PowerShell을 닫았다면 1단계에서 사용한 `$work`, `$python`, `$port`, `$backup`을 다시 지정하고 `Set-Location $work`를 실행한다.

```powershell
& $python .\audio_trial_162.py rollback $port $backup
```

원래 1.6.2가 보존됐는지 확인하고 백업한 부팅 선택으로 돌아간다. 화면에 `Original boot selection restored`가 뜨면 재시작 후 확인한다. **원복은 순정 슬롯으로 부팅하는 작업**이며, 반대 슬롯의 시험 앱은 다음 OTA가 교체할 수 있다. 반대 슬롯에 쓰던 중 전원이 끊겼다면 원래 슬롯이 우선 선택된 상태다. 케이블·포트를 확인하고 같은 백업으로 원복한다. 느린 USB 연결에서는 명령 끝에 `--baud 115200`을 붙일 수 있다.

다른 기기의 백업, 새 공식 OTA, 알 수 없는 부팅 기록 때문에 도구가 거부하면 임의 주소에 쓰거나 보호 기능을 해제하지 않는다. 원래 앱으로도 부팅할 수 없을 때는 공식 **M5Burner → StackChan → Only Official → StackChan-UserDemo → Download → Burn** 경로에서 해당 기기의 포트를 선택한다. 전체 공식 복구는 설정·바인딩을 다시 해야 할 수 있다. M5Burner에는 제조사 패키지를 사용한다. 이 도구가 만든 백업이나 앱 이미지를 M5Burner의 전체 패키지로 선택하면 안 된다. [공식 복구 절차와 화면](https://docs.m5stack.com/en/StackChan/)
