import { Link } from "react-router-dom";
import AuthLayout from "../components/AuthLayout";
import Loginbox from "../components/Loginbox";

export default function LoginPage() {
  return (
    <AuthLayout
      showNavbar
      links={
        <>
          <p>New to UniGuru? <Link className="auth-link" to="/signup">Create an account</Link></p>
          <Link className="auth-link auth-link--muted" to="/">Back to Home</Link>
        </>
      }
    >
      <Loginbox onLoginSuccess={() => {}} />
    </AuthLayout>
  );
}
