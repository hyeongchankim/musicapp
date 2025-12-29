import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload
from datetime import datetime
import io

# --- 설정 및 데이터 관리 ---
# [수정할 부분 1] 구글 스프레드시트 전체 URL
SHEET_URL = "https://docs.google.com/spreadsheets/d/1zIJrQmHW-fYdRjYjPIU5Fyu_UWx02TcrX3MMy8ysEP0/edit?gid=0#gid=0"

# [수정할 부분 2] 이미지를 저장할 구글 드라이브 폴더 ID (사전 준비 단계 참고)
DRIVE_FOLDER_ID = "1gQHOED-9g-3u7-VdIc6Tm2Fyqdo8ejPN"

# 구글 인증 범위 설정 (시트 및 드라이브 접근 권한)
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

# 인증 정보 로드 (Secrets에서 가져오기)
def get_credentials():
    credentials_info = st.secrets["gcp_service_account"]
    return Credentials.from_service_account_info(credentials_info, scopes=SCOPES)

# 구글 시트 클라이언트 가져오기
def get_google_sheet_client():
    creds = get_credentials()
    client = gspread.authorize(creds)
    return client.open_by_url(SHEET_URL).sheet1

# 구글 드라이브 서비스 가져오기
def get_drive_service():
    creds = get_credentials()
    # 'drive', 'v3' API 서비스 빌드
    service = build('drive', 'v3', credentials=creds)
    return service

# [신규 기능] 구글 드라이브에 파일 업로드 함수
def upload_to_drive(file_obj, filename, folder_id):
    try:
        service = get_drive_service()
        
        # 파일 메타데이터 설정 (이름, 저장될 부모 폴더 ID)
        file_metadata = {
            'name': filename,
            'parents': [folder_id]
        }
        
        # Streamlit 업로드 파일을 바이너리 스트림으로 변환
        media = MediaIoBaseUpload(io.BytesIO(file_obj.getvalue()), mimetype=file_obj.type, resumable=True)
        
        # 파일 업로드 실행 및 결과(webViewLink 필드) 요청
        file = service.files().create(
            body=file_metadata,
            media_body=media,
            fields='id, webViewLink'
        ).execute()
        
        # 업로드된 파일의 보기 링크 반환
        return file.get('webViewLink')
        
    except Exception as e:
        st.error(f"드라이브 업로드 실패: {e}")
        return None

# 데이터 로드 함수 (시트에서 읽기)
def load_data():
    try:
        sheet = get_google_sheet_client()
        data = sheet.get_all_records()
        
        if not data:
            # 데이터가 없을 경우 기본 구조 반환
            return pd.DataFrame(columns=["시간", "슬롯번호", "이름", "지망학교", "연주곡명", "이미지링크", "예약시간"])
            
        df = pd.DataFrame(data)
        # 숫자형 데이터 타입 보정
        if '슬롯번호' in df.columns:
            df['슬롯번호'] = pd.to_numeric(df['슬롯번호'], errors='coerce')
        return df
        
    except Exception as e:
        st.error(f"데이터를 불러오는데 실패했습니다: {e}")
        # 오류 발생 시 빈 데이터프레임 반환하여 앱 중단 방지
        return pd.DataFrame(columns=["시간", "슬롯번호", "이름", "지망학교", "연주곡명", "이미지링크", "예약시간"])

# 데이터 저장(추가) 함수 (시트에 쓰기)
def add_reservation(row_data):
    try:
        sheet = get_google_sheet_client()
        sheet.append_row(row_data)
        return True
    except Exception as e:
        st.error(f"시트 저장 중 오류가 발생했습니다: {e}")
        return False

# --- 메인 UI 구성 ---
st.set_page_config(page_title="입시 실기 예약 시스템", layout="wide")
st.title("🎹 2026학년도 음악대학 실기 연습홀 예약 (Drive + Sheets 연동)")

# 데이터 불러오기
df = load_data()

# 사이드바 메뉴
with st.sidebar:
    st.header("관리자 메뉴")
    st.success("데이터와 이미지가 구글 클라우드에 안전하게 저장됩니다.")
    st.markdown(f"[📂 구글 스프레드시트 열기]({SHEET_URL})")
    st.markdown(f"[🖼️ 구글 드라이브 폴더 열기](https://drive.google.com/drive/u/0/folders/{DRIVE_FOLDER_ID})")
    
    if st.button("새로고침"):
        st.rerun()

# 메인 예약 로직 (08:00 ~ 20:00)
start_hour = 8
end_hour = 20
slots_per_hour = 5

st.info("💡 예약 내역은 구글 시트에, 입금 내역 이미지는 구글 드라이브에 영구 보존됩니다.")

for h in range(start_hour, end_hour):
    current_time_str = f"{h:02d}:00"
    
    with st.expander(f"🕒 {current_time_str} - {h+1:02d}:00 예약 현황", expanded=True):
        cols = st.columns(slots_per_hour)
        
        for i in range(slots_per_hour):
            slot_num = i + 1
            col = cols[i]
            
            # 예약 여부 확인
            is_booked = False
            if not df.empty and '시간' in df.columns and '슬롯번호' in df.columns:
                check = df[(df['시간'] == current_time_str) & (df['슬롯번호'] == slot_num)]
                if not check.empty:
                    is_booked = True
            
            with col:
                if is_booked:
                    st.error(f"❌ {slot_num}번\n(마감)")
                else:
                    st.success(f"✅ {slot_num}번\n(가능)")
                    
                    with st.popover("예약하기"):
                        st.markdown(f"**{current_time_str} - {slot_num}번 연습실 신청**")
                        
                        with st.form(key=f"form_{current_time_str}_{slot_num}"):
                            name = st.text_input("이름 (필수)")
                            school = st.text_input("지망학교 (필수)")
                            song = st.text_input("연주곡명 (필수)")
                            payment_img = st.file_uploader("참가비 입금 내역 캡쳐 (필수)", type=['png', 'jpg', 'jpeg'])
                            
                            submit_btn = st.form_submit_button("신청서 제출")
                            
                            if submit_btn:
                                if not name or not school or not song or not payment_img:
                                    st.warning("⚠️ 모든 필수 항목을 입력해주세요.")
                                else:
                                    # --- 저장 프로세스 시작 ---
                                    with st.spinner("파일을 구글 드라이브에 업로드 중입니다... 잠시만 기다려주세요."):
                                        # 1. 이미지 파일명 생성
                                        clean_name = "".join(x for x in name if x.isalnum()) # 파일명에 특수문자 제거
                                        img_filename = f"{current_time_str}_{slot_num}번_{clean_name}_{payment_img.name}"
                                        
                                        # 2. 구글 드라이브에 업로드하고 링크 받기
                                        drive_link = upload_to_drive(payment_img, img_filename, DRIVE_FOLDER_ID)
                                        
                                        if drive_link:
                                            # 3. 구글 시트에 저장할 데이터 준비 (이미지 파일명 대신 링크 저장)
                                            booking_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                                            row_data = [
                                                current_time_str, 
                                                slot_num, 
                                                name, 
                                                school, 
                                                song, 
                                                drive_link, # 여기가 핵심! 링크가 저장됨
                                                booking_time
                                            ]
                                            
                                            # 4. 시트에 데이터 추가
                                            if add_reservation(row_data):
                                                st.success("예약이 성공적으로 완료되었습니다!")
                                                st.balloons() # 성공 축하 효과
                                                st.rerun()
                                        else:
                                            # 드라이브 업로드 실패 시 메시지 유지
                                            st.error("이미지 업로드에 실패하여 예약이 진행되지 않았습니다. 다시 시도해주세요.")