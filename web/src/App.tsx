import { useState } from 'react';
import ChatPage from './pages/ChatPage';
import LoginPage from './pages/LoginPage';

const ENTERED_KEY = 'ashen-wan:entered';

export default function App() {
  // Đã qua màn vào trong phiên này thì tải lại trang đi thẳng vào chat, không bắt chọn lại.
  const [entered, setEntered] = useState(() => sessionStorage.getItem(ENTERED_KEY) === '1');

  if (!entered) return <LoginPage onGuest={() => {
    sessionStorage.setItem(ENTERED_KEY, '1');
    setEntered(true);
  }} />;
  return <ChatPage />;
}
