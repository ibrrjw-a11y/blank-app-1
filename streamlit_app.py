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

def make_unique_columns(columns):
    """
    컬럼명 리스트를 받아서 중복된 이름이 있으면 _1, _2 등을 붙여 고유하게 만듭니다.
    예: ['이름', 'nan', '이름', 'nan'] -> ['이름', 'Unknown_0', '이름_1', 'Unknown_1']
    """
    seen = {}
    new_columns = []
    for col in columns:
        # 빈 값(NaN)이나 'nan' 문자열은 'Unknown'으로 통일
        col_str = str(col).strip()
        if col_str.lower() == 'nan' or col_str == '':
            col_str = "Unknown"
            
        if col_str in seen:
            seen[col_str] += 1
            new_columns.append(f"{col_str}_{seen[col_str]}")
        else:
            seen[col_str] = 0
            new_columns.append(col_str)
    return new_columns

@st.cache_data
def load_excel_data(file):
    xls = pd.read_excel(file, sheet_name=None, header=None)
    all_data = []
    
    required_keywords = ['송장번호', '상품명', '수량', '부서']
    
    for sheet_name, df in xls.items():
        if len(df) < 5 or '상품코드' in sheet_name:
            continue
            
        header_row_index = -1
        
        # 헤더 위치 찾기
        for i in range(min(30, len(df))):
            row_values = df.iloc[i].astype(str).values
            match_count = sum(1 for keyword in required_keywords if any(keyword in val for val in row_values))
            if match_count >= 2:
                header_row_index = i
                break
        
        if header_row_index != -1:
            # 데이터 추출
            df_clean = df.iloc[header_row_index+1:].copy()
            
            # [핵심 수정] 헤더 중복 방지 처리
            raw_header = df.iloc[header_row_index].tolist()
            unique_header = make_unique_columns(raw_header)
            df_clean.columns = unique_header
            
            # 시트 이름 추가
            df_clean['출고처(탭)'] = sheet_name
            
            # 상품명이 있는 데이터만 필터링 (빈 행 제거)
            if '상품명' in df_clean.columns:
                df_clean = df_clean[df_clean['상품명'].notna()]
                
            all_data.append(df_clean)
            
    if all_data:
        final_df = pd.concat(all_data, ignore_index=True)
        # NaN 값 처리 (에러 방지)
        final_df = final_df.fillna("")
        return final_df
    else:
        return pd.DataFrame()

# 메인 로직 시작
uploaded_file = st.file_uploader("엑셀 파일(.xlsx)을 업로드 해주세요.", type=['xlsx'])

if uploaded_file:
    try:
        with st.spinner('파일을 분석하고 통합하는 중입니다...'):
            df = load_excel_data(uploaded_file)
            
        if not df.empty:
            st.success(f"✅ 총 {len(df):,}건의 데이터를 성공적으로 불러왔습니다.")
            
            # ---------------------------------------------------------
            # 2. 사이드바 필터링
            # ---------------------------------------------------------
            st.sidebar.header("🔍 상세 검색 조건")
            
            # 날짜 변환
            if '일자' in df.columns:
                df['일자'] = df['일자'].astype(str).str[:10]

            # 필터 1: 부서
            if '부서' in df.columns:
                dept_options = [x for x in df['부서'].unique() if x != ""]
                dept_list = ['전체'] + sorted(list(set(dept_options))) # 중복 제거 후 정렬
                selected_dept = st.sidebar.selectbox("부서 선택", dept_list)
                if selected_dept != '전체':
                    df = df[df['부서'] == selected_dept]

            # 필터 2: 담당자
            if '담당' in df.columns:
                manager_input = st.sidebar.text_input("담당자 이름 검색 (엔터)")
                if manager_input:
                    df = df[df['담당'].astype(str).str.contains(manager_input)]
            
            # ---------------------------------------------------------
            # 3. 메인 대시보드
            # ---------------------------------------------------------
            
            # 상단 요약 카드
            col1, col2, col3 = st.columns(3)
            col1.metric("조회된 건수", f"{len(df):,}건")
            
            total_qty = 0
            if '수량' in df.columns:
                qty_series = pd.to_numeric(df['수량'], errors='coerce').fillna(0)
                total_qty = qty_series.sum()
            col2.metric("총 출고 수량", f"{total_qty:,.0f}개")
            
            unique_products = df['상품명'].nunique() if '상품명' in df.columns else 0
            col3.metric("출고 상품 종류", f"{unique_products}종")

            st.divider()

            # 탭 구성
            tab1, tab2 = st.tabs(["📊 상품별 통계", "📋 상세 내역 리스트"])

            with tab1:
                if '상품명' in df.columns and '수량' in df.columns:
                    st.subheader("상품별 출고 합계 TOP 20")
                    
                    # 수량 집계를 위한 임시 컬럼 생성
                    df['집계용_수량'] = pd.to_numeric(df['수량'], errors='coerce').fillna(0)
                    
                    pivot = df.groupby('상품명')['집계용_수량'].sum().reset_index()
                    pivot = pivot.rename(columns={'집계용_수량': '수량'})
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