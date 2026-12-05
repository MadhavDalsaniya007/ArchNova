import React from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppProvider } from "./context/AppContext";
import ToastContainer from "./components/ToastContainer";
import Landing from "./pages/Landing";
import Planner from "./pages/Planner";
import Dashboard from "./pages/Dashboard";
import Plots from "./pages/Plots";
import ShareView from "./pages/ShareView";
import AuthPage from "./pages/AuthPage";

export default function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/app" element={<Planner />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/plots" element={<Plots />} />
          <Route path="/plots/:size" element={<Plots />} />
          <Route path="/share/:id" element={<ShareView />} />
          <Route path="/login" element={<AuthPage mode="login" />} />
          <Route path="/register" element={<AuthPage mode="register" />} />
        </Routes>
        <ToastContainer />
      </BrowserRouter>
    </AppProvider>
  );
}
