import { Outlet } from 'react-router-dom';
import { Sidebar } from './Sidebar';

export default function Layout() {
  return (
    <div className="flex h-screen overflow-hidden bg-[#f6f1ea]">
      <Sidebar />
      <main className="flex-1 overflow-hidden bg-[#f6f1ea]">
        <Outlet />
      </main>
    </div>
  );
}
