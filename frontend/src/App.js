import "@/App.css";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider } from "@/contexts/AuthContext";
import ProtectedRoute from "@/components/ProtectedRoute";
import AppShell from "@/components/AppShell";
import Login from "@/pages/Login";
import Register from "@/pages/Register";
import Dashboard from "@/pages/Dashboard";
import OptionChain from "@/pages/OptionChain";
import Charts from "@/pages/Charts";
import Scanners from "@/pages/Scanners";
import Strategies from "@/pages/Strategies";
import Portfolio from "@/pages/Portfolio";
import Brokers from "@/pages/Brokers";
import Risk from "@/pages/Risk";
import AIAssistantPage from "@/pages/AIAssistantPage";
import FyersPage from "@/pages/FyersPage";
import Settings from "@/pages/Settings";
import { Toaster } from "@/components/ui/sonner";

export default function App() {
  return (
    <div className="App">
      <BrowserRouter>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <AppShell />
                </ProtectedRoute>
              }
            >
              <Route index element={<Dashboard />} />
              <Route path="options" element={<OptionChain />} />
              <Route path="charts" element={<Charts />} />
              <Route path="scanners" element={<Scanners />} />
              <Route path="strategies" element={<Strategies />} />
              <Route path="portfolio" element={<Portfolio />} />
              <Route path="brokers" element={<Brokers />} />
              <Route path="risk" element={<Risk />} />
              <Route path="ai" element={<AIAssistantPage />} />
              <Route path="fyers" element={<FyersPage />} />
              <Route path="settings" element={<Settings />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
          <Toaster theme="dark" position="bottom-right" />
        </AuthProvider>
      </BrowserRouter>
    </div>
  );
}
