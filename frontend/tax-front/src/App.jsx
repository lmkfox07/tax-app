import React, { useState, useEffect } from 'react';
import axios from 'axios';

const BASE_URL = "/api";
//const BASE_URL = "http://tax.bluedeers.co.kr:8000/api";

function App() {
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [token, setToken] = useState(""); 
  const [isRegisterMode, setIsRegisterMode] = useState(false);
  const [authData, setAuthData] = useState({ username: '', password: '', email: '' });
  const [expenses, setExpenses] = useState([]);
  const [summary, setSummary] = useState({
    total_expenses: 0, risk_count: 0, no_proof_count: 0, expected_income: 0, category_totals: {}
  });
  const [formData, setFormData] = useState({
    date: new Date().toISOString().split('T')[0], store_name: '', amount: '', detail_item: '', payment_method: '카드', has_proof: true
  });
  // 💡 선택한 파일 상태 저장을 위한 State 추가
  const [receiptFile, setReceiptFile] = useState(null);

  useEffect(() => {
    const interceptor = axios.interceptors.request.use((config) => {
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
      return config;
    }, (error) => Promise.reject(error));

    return () => axios.interceptors.request.eject(interceptor);
  }, [token]);

  const refreshData = async (activeToken) => {
    const currentToken = activeToken || token;
    if (!currentToken) return;

    try {
      const config = { headers: { Authorization: `Bearer ${currentToken}` } };
      const [listRes, summaryRes] = await Promise.all([
        axios.get(`${BASE_URL}/expenses`, config),
        axios.get(`${BASE_URL}/dashboard/summary`, config)
      ]);
      setExpenses(listRes.data);
      setSummary(summaryRes.data);
    } catch (error) {
      if (error.response && error.response.status === 401) {
        alert("세션 유효성 검증에 실패했습니다. 다시 로그인해 주세요.");
        handleLogout();
      }
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    try {
      await axios.post(`${BASE_URL}/register`, {
        username: authData.username, password: authData.password, email: authData.email || null
      });
      alert("회원가입이 완료되었습니다! 로그인 해주세요.");
      setIsRegisterMode(false);
      setAuthData({ username: '', password: '', email: '' });
    } catch (err) {
      alert(err.response?.data?.detail || "회원가입 실패");
    }
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    const bodyFormData = new FormData();
    bodyFormData.append("username", authData.username);
    bodyFormData.append("password", authData.password);
    try {
      const res = await axios.post(`${BASE_URL}/login`, bodyFormData);
      const accessToken = res.data.access_token;
      await refreshData(accessToken);
      setToken(accessToken);
      setIsLoggedIn(true); 
      setAuthData({ username: '', password: '', email: '' });
    } catch (err) {
      alert("로그인 실패: 정보를 다시 확인해 주세요.");
    }
  };

  const handleLogout = () => {
    setToken("");
    setIsLoggedIn(false);
    setExpenses([]);
  };

  // 💡 [핵심 수정] 파일 업로드를 지원하기 위해 JSON 전송 방식에서 FormData 전송 방식으로 변경했습니다.
  const handleSubmitExpense = async (e) => {
    e.preventDefault();
    if (!formData.store_name || !formData.amount) return alert("거래처명과 금액을 입력해주세요.");
    
    const sendData = new FormData();
    sendData.append("date", formData.date);
    sendData.append("store_name", formData.store_name);
    sendData.append("amount", parseInt(formData.amount, 10));
    sendData.append("detail_item", formData.detail_item || "");
    sendData.append("payment_method", formData.payment_method);
    sendData.append("has_proof", formData.has_proof);
    if (receiptFile) {
      sendData.append("receipt_file", receiptFile);
    }

    try {
      await axios.post(`${BASE_URL}/expenses`, sendData, {
        headers: { "Content-Type": "multipart/form-data" }
      });
      setFormData({ date: new Date().toISOString().split('T')[0], store_name: '', amount: '', detail_item: '', payment_method: '카드', has_proof: true });
      setReceiptFile(null); // 파일 입력 초기화
      document.getElementById("fileInput").value = ""; // HTML 엘리먼트 초기화
      refreshData(token);
    } catch (error) {
      alert("데이터 및 영수증 저장에 실패했습니다.");
    }
  };

  const handleDownloadHometax = () => {
    if (!token) return;
    axios({ url: `${BASE_URL}/export/hometax`, method: 'GET', responseType: 'blob', headers: { Authorization: `Bearer ${token}` } })
      .then((res) => {
        const url = window.URL.createObjectURL(new Blob([res.data]));
        const link = document.createElement('a');
        link.href = url;
        link.setAttribute('download', 'hometax_upload_auto.csv');
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
      }).catch(() => alert("다운로드 실패"));
  };

  const handleExpenseChange = (e) => {
    const { name, value, type, checked } = e.target;
    setFormData({ ...formData, [name]: type === 'checkbox' ? checked : value });
  };

  if (!isLoggedIn || !token) {
    return (
      <div style={styles.authContainer}>
        <div style={styles.authCard}>
          <h2>🔒 AI 세무장부 시스템 로그인</h2>
          <form onSubmit={isRegisterMode ? handleRegister : handleLogin} style={styles.authForm}>
            <input type="text" placeholder="아이디" value={authData.username} onChange={(e) => setAuthData({...authData, username: e.target.value})} style={styles.authInput} />
            <input type="password" placeholder="비밀번호" value={authData.password} onChange={(e) => setAuthData({...authData, password: e.target.value})} style={styles.authInput} />
            <button type="submit" style={styles.authBtn}>{isRegisterMode ? "가입하기" : "로그인"}</button>
          </form>
          <div style={{ marginTop: '20px', fontSize: '14px' }}>
            <span onClick={() => setIsRegisterMode(!isRegisterMode)} style={{ color: '#1a73e8', cursor: 'pointer', fontWeight: 'bold' }}>
              {isRegisterMode ? "로그인하러 가기" : "회원가입 하러가기"}
            </span>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div style={styles.container}>
      <header style={styles.header}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div>
            <h1 style={styles.title}>종합소득세 AI 자동화 경비 관리 시스템</h1>
            <p style={styles.subtitle}>영수증 이미지 아카이빙 모듈 탑재 완료</p>
          </div>
          <button onClick={handleLogout} style={styles.logoutBtn}>🔓 안전 로그아웃</button>
        </div>
      </header>

      <section style={styles.dashboardGrid}>
        <div style={{ ...styles.card, borderLeft: '5px solid #1a73e8' }}><div style={styles.cardLabel}>💰 총 필요경비 합계</div><div style={styles.cardValue}>{summary.total_expenses.toLocaleString()} 원</div></div>
        <div style={{ ...styles.card, borderLeft: '5px solid #34a853' }}><div style={styles.cardLabel}>📉 예상 과세소득</div><div style={styles.cardValue}>{summary.expected_income.toLocaleString()} 원</div></div>
        <div style={{ ...styles.card, borderLeft: '5px solid #ea4335' }}><div style={styles.cardLabel}>⚠️ 위험 경비 의심 건수</div><div style={styles.cardValue}>{summary.risk_count} 건</div></div>
        <div style={{ ...styles.card, borderLeft: '5px solid #fabc05', textAlign: 'center', justifyContent: 'center' }}>
          <button onClick={handleDownloadHometax} style={styles.downloadBtn}>⬇️ 홈택스 파일 다운로드</button>
        </div>
      </section>

      <div style={styles.mainLayout}>
        <div style={styles.leftColumn}>
          <section style={styles.formSection}>
            <h2 style={styles.sectionTitle}>✍️ 새 거래내역 입력</h2>
            <form onSubmit={handleSubmitExpense}>
              <div style={styles.formGroup}><label>날짜</label><input type="date" name="date" value={formData.date} onChange={handleExpenseChange} style={styles.input} /></div>
              <div style={styles.formGroup}><label>거래처/장소</label><input type="text" name="store_name" value={formData.store_name} onChange={handleExpenseChange} style={styles.input} /></div>
              <div style={styles.formGroup}><label>금액</label><input type="number" name="amount" value={formData.amount} onChange={handleExpenseChange} style={styles.input} /></div>
              <div style={styles.formGroup}><label>세부 항목</label><input type="text" name="detail_item" value={formData.detail_item} onChange={handleExpenseChange} style={styles.input} /></div>
              <div style={styles.formGroup}>
                <label>결제 수단</label>
                <select name="payment_method" value={formData.payment_method} onChange={handleExpenseChange} style={styles.input}>
                  <option value="카드">신용/체크카드</option><option value="계좌이체">계좌이체</option><option value="현금">현금영수증</option>
                </select>
              </div>
              {/* 💡 영수증 파일 첨부 입력 칸 추가 */}
              <div style={styles.formGroup}>
                <label style={{ fontWeight: 'bold', color: '#1a73e8' }}>📸 영수증 첨부 (이미지 파일)</label>
                <input type="file" id="fileInput" accept="image/*" onChange={(e) => setReceiptFile(e.target.files[0])} style={styles.input} />
              </div>
              <div style={{ ...styles.formGroup, flexDirection: 'row', alignItems: 'center', gap: '10px', marginTop: '10px' }}>
                <input type="checkbox" name="has_proof" checked={formData.has_proof} onChange={handleExpenseChange} id="proof" />
                <label htmlFor="proof" style={{ cursor: 'pointer' }}>적격 증빙 서류 보유</label>
              </div>
              <button type="submit" style={styles.submitBtn}>AI 분석 및 저장하기</button>
            </form>
          </section>
        </div>

        <div style={styles.rightColumn}>
          <section style={styles.tableSection}>
            <h2 style={styles.sectionTitle}>🔍 실시간 경비 판별 내역 모니터링</h2>
            <table style={styles.table}>
              <thead><tr style={styles.thRow}><th>날짜</th><th>거래처</th><th>금액</th><th>AI 분류</th><th>위험도</th><th>영수증</th><th>판별 사유</th></tr></thead>
              <tbody>
                {expenses.length === 0 ? (
                  <tr><td colSpan="7" style={styles.noData}>등록된 경비 데이터가 없습니다.</td></tr>
                ) : (
                  expenses.map((item) => (
                    <tr key={item.id} style={styles.tr}>
                      <td>{item.date}</td><td style={{ fontWeight: 'bold' }}>{item.store_name}</td><td>{item.amount.toLocaleString()}원</td>
                      <td><span style={styles.categoryBadge}>{item.category_name || "기타"}</span></td>
                      <td>
                        <span style={{
                          ...styles.riskBadge,
                          backgroundColor: item.risk_level === '정상' ? '#e6f4ea' : item.risk_level === '중간' ? '#fef7e0' : '#fce8e6',
                          color: item.risk_level === '정상' ? '#137333' : item.risk_level === '중간' ? '#b06000' : '#c5221f'
                        }}>{item.risk_level}</span>
                      </td>
                      {/* 💡 목록에 영수증 확인 버튼 추가 */}
                      <td>
                        {item.receipt_url ? (
                          <a href={item.receipt_url} target="_blank" rel="noreferrer" style={styles.receiptLink}>보기 📄</a>
                        ) : (
                          <span style={{ color: '#ccc' }}>없음</span>
                        )}
                      </td>
                      <td style={styles.reasonCell}>{item.risk_reason}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </section>
        </div>
      </div>
    </div>
  );
}

const styles = {
  authContainer: { display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '100vh', backgroundColor: '#f1f3f4', fontFamily: 'system-ui, sans-serif' },
  authCard: { width: '100%', maxWidth: '400px', backgroundColor: '#fff', padding: '40px', borderRadius: '8px', boxShadow: '0 4px 12px rgba(0,0,0,0.1)', textAlign: 'center' },
  authForm: { display: 'flex', flexDirection: 'column', gap: '15px', marginTop: '25px' },
  authInput: { padding: '12px', borderRadius: '4px', border: '1px solid #dadce0', fontSize: '15px' },
  authBtn: { padding: '12px', backgroundColor: '#1a73e8', color: '#fff', border: 'none', borderRadius: '4px', cursor: 'pointer', fontWeight: 'bold', fontSize: '16px' },
  container: { maxWidth: '1400px', margin: '0 auto', padding: '20px', fontFamily: 'system-ui, sans-serif', color: '#333' },
  header: { marginBottom: '25px', borderBottom: '1px solid #e0e0e0', paddingBottom: '15px' },
  title: { color: '#1a73e8', margin: '0 0 5px 0', fontSize: '26px' },
  subtitle: { color: '#777', margin: 0, fontSize: '14px' },
  logoutBtn: { padding: '8px 15px', backgroundColor: '#fce8e6', color: '#c5221f', border: '1px solid #fad2cf', borderRadius: '4px', cursor: 'pointer', fontWeight: 'bold' },
  dashboardGrid: { display: 'flex', gap: '20px', marginBottom: '25px', flexWrap: 'wrap' },
  card: { flex: '1 1 250px', backgroundColor: '#fff', padding: '20px', borderRadius: '8px', boxShadow: '0 2px 5px rgba(0,0,0,0.05)', display: 'flex', flexDirection: 'column', gap: '5px', background: '#fafafa' },
  cardLabel: { fontSize: '13px', color: '#666', fontWeight: 'bold' },
  cardValue: { fontSize: '22px', fontWeight: 'bold', color: '#202124' },
  downloadBtn: { padding: '10px 15px', backgroundColor: '#34a853', color: '#fff', border: 'none', borderRadius: '5px', cursor: 'pointer', fontWeight: 'bold', fontSize: '14px' },
  mainLayout: { display: 'flex', gap: '25px', flexWrap: 'wrap' },
  leftColumn: { flex: '1 1 350px', display: 'flex', flexDirection: 'column', gap: '20px' },
  rightColumn: { flex: '2 2 700px', minWidth: '350px' },
  formSection: { backgroundColor: '#fff', padding: '20px', borderRadius: '8px', border: '1px solid #e0e0e0' },
  sectionTitle: { margin: '0 0 15px 0', fontSize: '16px', borderBottom: '1px solid #eee', paddingBottom: '8px', fontWeight: 'bold' },
  formGroup: { display: 'flex', flexDirection: 'column', gap: '5px', marginBottom: '12px' },
  input: { padding: '8px 12px', borderRadius: '4px', border: '1px solid #ccc', fontSize: '14px' },
  submitBtn: { width: '100%', padding: '12px', backgroundColor: '#1a73e8', color: '#fff', border: 'none', borderRadius: '4px', cursor: 'pointer', fontWeight: 'bold', fontSize: '14px', marginTop: '10px' },
  tableSection: { backgroundColor: '#fff', padding: '20px', borderRadius: '8px', border: '1px solid #e0e0e0', overflowX: 'auto' },
  table: { width: '100%', borderCollapse: 'collapse', textAlign: 'left' },
  thRow: { backgroundColor: '#f8f9fa', borderBottom: '2px solid #eee', height: '40px' },
  tr: { borderBottom: '1px solid #f1f1f1', height: '45px' },
  noData: { textAlign: 'center', padding: '30px', color: '#999', fontSize: '14px' },
  categoryBadge: { backgroundColor: '#e8f0fe', color: '#1a73e8', padding: '3px 6px', borderRadius: '4px', fontSize: '12px', fontWeight: 'bold' },
  riskBadge: { padding: '3px 6px', borderRadius: '4px', fontSize: '12px', fontWeight: 'bold' },
  reasonCell: { fontSize: '13px', color: '#666' },
  receiptLink: { display: 'inline-block', padding: '4px 8px', backgroundColor: '#e8f0fe', color: '#1a73e8', borderRadius: '4px', textDecoration: 'none', fontWeight: 'bold', fontSize: '13px' }
};

export default App;
