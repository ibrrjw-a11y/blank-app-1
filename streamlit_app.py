import streamlit as st
import pandas as pd
import io

# 페이지 설정
st.set_page_config(page_title="출고 데이터 통합 대시보드", layout="wide")

# 타이틀 및 설명
st.title("📦 비매출 출고 내역 통합 관리 시스템")
st.markdown("""
이 시스템은 여러 탭으로 나누어진 출고 내역 엑셀 파일을 업로드하면 
자동으로 하나로 합쳐서 통계와 조회를 할 수 있게 도와줍니다.
""")

# 1. 파일 업로드 기능
uploaded_file = st.file_uploader("엑셀 파일(.xlsx)을 업로드 해주세요.", type=['xlsx'])

@st.cache_data
def load_excel_data(file):
    """
    엑셀 파일을 읽어서 모든 시트의 데이터를 병합하는 함수
    - 상단의 안내 문구(Garbage data)를 자동으로 건너뜁니다.
    - '송장번호', '상품명' 같은 핵심 키워드가 있는 줄을 헤더로 인식합니다.
    """
    xls = pd.read_excel(file, sheet_name=None, header=None) # 헤더 없이 일단 다 읽음
    all_data = []
    
    # 필수 컬럼 키워드 (이 단어들이 포함된 행을 헤더로 간주)
    required_keywords = ['송장번호', '상품명', '수량', '부서']
    
    for sheet_name, df in xls.items():
        # 데이터가 너무 적거나(빈 시트), '상품코드' 같은 참조 시트는 건너뜀
        if len(df) < 5 or '상품코드' in sheet_name:
            continue
            
        header_row_index = -1
        
        # 상위 30행을 스캔하여 헤더 위치 찾기
        for i in range(min(30, len(df))):
            row_values = df.iloc[i].astype(str).values
            # 핵심 키워드가 2개 이상 포함된 행을 찾으면 그곳이 헤더
            match_count = sum(1 for keyword in required_keywords if any(keyword in val for val in row_values))
            if match_count >= 2:
                header_row_index = i
                break
        
        if header_row_index != -1:
            # 헤더를 적용하여 다시 데이터프레임 생성
            df_clean = df.iloc[header_row_index+1:].copy()
            df_clean.columns = df.iloc[header_row_index]
            
            # 시트 이름(창고/탭 구분) 추가
            df_clean['출고처(탭)'] = sheet_name
            
            # 필요한 경우 데이터 클렌징 (상품명이 비어있는 행 제거 등)
            if '상품명' in df_clean.columns:
                df_clean = df_clean[df_clean['상품명'].notna()]
                
            all_data.append(df_clean)
            
    if all_data:
        return pd.concat(all_data, ignore_index=True)
    else:
        return pd.DataFrame()

if uploaded_file:
    try:
        with st.spinner('파일을 분석하고 통합하는 중입니다...'):
            df = load_excel_data(uploaded_file)
            
        if not df.empty:
            st.success(f"✅ 총 {len(df):,}건의 데이터를 성공적으로 불러왔습니다.")
            
            # ---------------------------------------------------------
            # 2. 사이드바 필터링 (동적 필터)
            # ---------------------------------------------------------
            st.sidebar.header("🔍 상세 검색 조건")
            
            # 날짜 변환 (가능한 경우)
            if '일자' in df.columns:
                df['일자'] = pd.to_datetime(df['일자'], errors='coerce').dt.date

            # 필터 1: 부서
            if '부서' in df.columns:
                dept_list = ['전체'] + sorted(list(df['부서'].dropna().unique()))
                selected_dept = st.sidebar.selectbox("부서 선택", dept_list)
                if selected_dept != '전체':
                    df = df[df['부서'] == selected_dept]

            # 필터 2: 담당자
            if '담당' in df.columns:
                manager_input = st.sidebar.text_input("담당자 이름 검색 (엔터)")
                if manager_input:
                    df = df[df['담당'].astype(str).str.contains(manager_input)]

            # 필터 3: 상품명
            if '상품명' in df.columns:
                product_input = st.sidebar.text_input("상품명 검색 (엔터)")
                if product_input:
                    df = df[df['상품명'].astype(str).str.contains(product_input)]

            # ---------------------------------------------------------
            # 3. 메인 대시보드 (통계 및 데이터)
            # ---------------------------------------------------------
            
            # 상단 요약 카드
            col1, col2, col3 = st.columns(3)
            col1.metric("조회된 건수", f"{len(df):,}건")
            
            total_qty = 0
            if '수량' in df.columns:
                # 수량이 숫자가 아닌 경우(문자 섞임) 처리
                df['수량'] = pd.to_numeric(df['수량'], errors='coerce').fillna(0)
                total_qty = df['수량'].sum()
            col2.metric("총 출고 수량", f"{total_qty:,.0f}개")
            
            unique_products = df['상품명'].nunique() if '상품명' in df.columns else 0
            col3.metric("출고 상품 종류", f"{unique_products}종")

            st.divider()

            # 탭 구성
            tab1, tab2 = st.tabs(["📊 상품별 통계", "📋 상세 내역 리스트"])

            with tab1:
                if '상품명' in df.columns and '수량' in df.columns:
                    st.subheader("상품별 출고 합계 TOP 20")
                    # 피벗 테이블 생성
                    pivot = df.groupby('상품명')['수량'].sum().reset_index()
                    pivot = pivot.sort_values(by='수량', ascending=False).head(20)
                    
                    st.bar_chart(pivot.set_index('상품명'))
                    st.dataframe(pivot, use_container_width=True)
                else:
                    st.warning("통계를 낼 '상품명' 또는 '수량' 컬럼을 찾을 수 없습니다.")

            with tab2:
                st.subheader("필터링된 상세 내역")
                st.dataframe(df)

        else:
            st.error("데이터를 찾을 수 없습니다. 엑셀 파일 형식을 확인해주세요.")

    except Exception as e:
        st.error(f"오류가 발생했습니다: {e}")