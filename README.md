import streamlit as st
import pandas as pd
import io

# 페이지 기본 설정
st.set_page_config(page_title="출고 데이터 통계 분석기", layout="wide")

st.title("📦 출고 데이터 통합 대시보드")
st.markdown("엑셀 파일을 업로드하면 **모든 시트를 자동으로 합쳐서** 보여줍니다.")

# 1. 파일 업로드 섹션
uploaded_file = st.file_uploader("엑셀 또는 CSV 파일을 업로드하세요", type=['xlsx', 'csv'])

if uploaded_file is not None:
    try:
        # 데이터 로드 함수 (캐싱으로 속도 최적화)
        @st.cache_data
        def load_data(file):
            if file.name.endswith('.csv'):
                return pd.read_csv(file)
            else:
                # 엑셀의 경우 모든 시트를 읽어옴 (sheet_name=None)
                xls = pd.read_excel(file, sheet_name=None)
                
                # 모든 시트의 데이터를 하나의 리스트로 모음
                all_data = []
                for sheet_name, df in xls.items():
                    # 시트 이름도 데이터에 포함 (어떤 창고/시트에서 왔는지 구분용)
                    df['Source_Sheet'] = sheet_name 
                    all_data.append(df)
                
                # 하나로 병합 (concat)
                return pd.concat(all_data, ignore_index=True)

        # 데이터 로딩 실행
        raw_df = load_data(uploaded_file)
        
        st.success(f"총 {len(raw_df):,}건의 데이터를 성공적으로 불러왔습니다!")

        # ---------------------------------------------------------
        # 2. 사이드바: 데이터 전처리 및 필터 설정
        # ---------------------------------------------------------
        st.sidebar.header("🔍 필터 옵션")

        # 헤더(컬럼명) 정리가 필요할 수 있으므로 컬럼 확인
        all_columns = raw_df.columns.tolist()

        # (1) 통계 기준 선택 (예: 부서, 담당, 상품명)
        st.sidebar.subheader("1. 통계 기준 (Group By)")
        group_col = st.sidebar.selectbox(
            "무엇을 기준으로 묶을까요?", 
            all_columns, 
            index=all_columns.index('상품명') if '상품명' in all_columns else 0
        )

        # (2) 집계 대상 선택 (예: 수량)
        st.sidebar.subheader("2. 집계 대상 (Sum)")
        value_cols = st.sidebar.multiselect(
            "어떤 값의 합계를 볼까요? (숫자형)", 
            raw_df.select_dtypes(include=['number']).columns.tolist(),
            default=['수량'] if '수량' in raw_df.columns else []
        )

        # (3) 데이터 필터링 (예: 특정 부서만 보기)
        st.sidebar.subheader("3. 상세 필터")
        filter_col = st.sidebar.selectbox("필터할 컬럼 선택 (옵션)", ["전체 보기"] + all_columns)
        
        filtered_df = raw_df.copy()
        
        if filter_col != "전체 보기":
            unique_values = raw_df[filter_col].unique()
            selected_values = st.sidebar.multiselect(f"{filter_col} 선택", unique_values, default=unique_values)
            filtered_df = filtered_df[filtered_df[filter_col].isin(selected_values)]

        # ---------------------------------------------------------
        # 3. 메인 화면: 통계 결과 출력
        # ---------------------------------------------------------
        
        col1, col2 = st.columns([1, 1])

        with col1:
            st.subheader("📊 통계 요약")
            if group_col and value_cols:
                # 피벗 테이블 생성
                pivot_df = filtered_df.groupby(group_col)[value_cols].sum().sort_values(by=value_cols[0], ascending=False)
                st.dataframe(pivot_df, use_container_width=True)
            else:
                st.info("사이드바에서 집계 대상을 선택해주세요.")

        with col2:
            st.subheader("📈 시각화")
            if group_col and value_cols:
                st.bar_chart(pivot_df)

        # ---------------------------------------------------------
        # 4. 원본 데이터 조회 (필터 적용됨)
        # ---------------------------------------------------------
        with st.expander("📂 필터링된 원본 데이터 보기 (클릭)"):
            st.dataframe(filtered_df)

    except Exception as e:
        st.error(f"파일을 읽는 중 오류가 발생했습니다: {e}")