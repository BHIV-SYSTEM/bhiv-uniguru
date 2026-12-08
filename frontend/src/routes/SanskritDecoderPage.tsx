import React from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Navbar";
import SanskritDecoder from "../components/SanskritDecoder";
import { useAuth } from "../context/AuthContext";

const SanskritDecoderPage: React.FC = () => {
  const { logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    try {
      await logout(navigate);
    } catch (err) {
      console.error("Logout failed:", err);
    }
  };

  return (
    <div className="relative min-h-screen bg-transparent text-ink transition-colors duration-200">
      <div className="relative z-20">
        <Navbar onLogout={handleLogout} isChatStarted={false} />
      </div>
      <div className="relative z-10 pt-16 overflow-y-auto">
        <SanskritDecoder />
      </div>
    </div>
  );
};

export default SanskritDecoderPage;
