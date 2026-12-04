
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import { faHome, faArrowLeft, faExclamationTriangle } from "@fortawesome/free-solid-svg-icons";
import BubblyButton from "../components/BubblyButton";
import uniguru from "../assets/uni-logo.png";

const NotFoundPage = () => {
  const navigate = useNavigate();
  const { isLoggedIn } = useAuth();

  return (
    <main lang="en" className="relative flex min-h-screen items-center justify-center px-4 pb-24 pt-8 sm:pt-12">
      {/* Content */}
      <div className="relative z-10 mx-auto w-full max-w-2xl text-center">
        {/* Logo */}
        <div className="mb-5 flex items-center justify-center gap-3">
          <img
            src={uniguru}
            alt=""
            className="h-12 w-12 object-contain sm:h-14 sm:w-14"
          />
          <span className="text-xl font-semibold text-[var(--ui-gold)]">UniGuru</span>
        </div>

        {/* 404 Icon */}
        <div className="mb-2 text-[var(--ui-gold)]" aria-hidden="true">
          <FontAwesomeIcon icon={faExclamationTriangle} className="text-3xl" />
        </div>

        {/* 404 Text */}
        <div className="mb-8">
          <p className="mb-1 text-sm font-semibold text-[var(--ui-gold)]">404</p>
          <h1 className="ui-title mb-3">Page Not Found</h1>
          <p className="ui-muted mb-2 text-base">
            Oops! The page you're looking for doesn't exist.
          </p>
          <p className="ui-muted text-sm">
            It might have been moved, deleted, or you entered the wrong URL.
          </p>
        </div>

        {/* Action Buttons */}
        <div className="flex flex-col sm:flex-row gap-4 justify-center items-center">
          <BubblyButton
            onClick={() => navigate("/")}
            variant="primary"
            className="flex items-center space-x-2 px-6 py-3 text-base font-medium"
          >
            <FontAwesomeIcon icon={faHome} className="text-sm" />
            <span>Go Home</span>
          </BubblyButton>

          <BubblyButton
            onClick={() => navigate(-1)}
            variant="secondary"
            className="flex items-center space-x-2 px-6 py-3 text-base font-medium"
          >
            <FontAwesomeIcon icon={faArrowLeft} className="text-sm" />
            <span>Go Back</span>
          </BubblyButton>
        </div>

        {/* Additional Help */}
        <div className="ui-card mt-8 p-4 sm:p-6">
          <h2 className="mb-3 text-lg font-semibold">
            Need Help?
          </h2>
          <p className="text-gray-300 text-sm mb-4">
            If you believe this is an error, you can try these options:
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
            <div className="flex items-center space-x-2 text-gray-400">
              <span className="w-2 h-2 bg-yellow-500 rounded-full"></span>
              <span>Check the URL for typos</span>
            </div>
            <div className="flex items-center space-x-2 text-gray-400">
              <span className="w-2 h-2 bg-yellow-500 rounded-full"></span>
              <span>Try refreshing the page</span>
            </div>
            <div className="flex items-center space-x-2 text-gray-400">
              <span className="w-2 h-2 bg-yellow-500 rounded-full"></span>
              <span>Go back to the homepage</span>
            </div>
            <div className="flex items-center space-x-2 text-gray-400">
              <span className="w-2 h-2 bg-yellow-500 rounded-full"></span>
              <span>Contact support if needed</span>
            </div>
          </div>
        </div>

        {/* Quick Navigation */}
        <div className="mt-8">
          <p className="ui-muted mb-4 text-sm">Quick Navigation:</p>
          <div className="flex flex-wrap justify-center gap-3">
            <button
              onClick={() => navigate("/")}
              className="ui-button ui-button--outline"
            >
              Home
            </button>
            <button
              onClick={() => navigate(isLoggedIn ? "/chatpage" : "/login")}
              className="ui-button ui-button--outline"
            >
              Chat
            </button>
            <button
              onClick={() => navigate("/login")}
              className="ui-button ui-button--outline"
            >
              Login
            </button>
            <button
              onClick={() => navigate("/signup")}
              className="ui-button ui-button--outline"
            >
              Sign Up
            </button>
          </div>
        </div>
      </div>
    </main>
  );
};

export default NotFoundPage;
