import { Link } from "react-router-dom";
import AuthLayout from "../components/AuthLayout";
import Signupbox from "../components/Signupbox";

export default function SignupPage() {
  return (
    <AuthLayout
      showNavbar
      links={
        <>
          <p>Already have an account? <Link className="auth-link" to="/login">Log in</Link></p>
          <div className="auth-link-row">
            <Link className="auth-link auth-link--muted" to="/forgot-password">Forgot your password?</Link>
            <Link className="auth-link auth-link--muted" to="/">Back to Home</Link>
          </div>
        </>
      }
    >
      <Signupbox />
    </AuthLayout>
  );
}
