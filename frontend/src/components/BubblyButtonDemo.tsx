import React from 'react';
import BubblyButton from './BubblyButton';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faHeart, faDownload, faTrash, faExclamationTriangle, faCheck } from '@fortawesome/free-solid-svg-icons';

const BubblyButtonDemo: React.FC = () => {
  return (
    <main lang="en" className="relative min-h-screen pl-4 pr-[4.75rem] pb-24 pt-8 sm:px-6 sm:pt-12">
      {/* Demo Container */}
      <div className="relative z-10 max-w-4xl mx-auto">
        <h1 className="ui-title mb-8 text-center">
          Bubbly Button Showcase
        </h1>
        
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          
          {/* Primary Variant */}
          <div className="ui-card p-5 sm:p-6">
            <h2 className="mb-4 text-xl font-semibold">Primary</h2>
            <div className="space-y-4">
              <BubblyButton variant="primary">
                Click Me!
              </BubblyButton>
              <BubblyButton variant="primary" className="w-full">
                Full Width
              </BubblyButton>
              <BubblyButton variant="primary">
                <FontAwesomeIcon icon={faHeart} className="mr-2" />
                With Icon
              </BubblyButton>
            </div>
          </div>

          {/* Secondary Variant */}
          <div className="ui-card p-5 sm:p-6">
            <h2 className="mb-4 text-xl font-semibold">Secondary</h2>
            <div className="space-y-4">
              <BubblyButton variant="secondary">
                Sign Up
              </BubblyButton>
              <BubblyButton variant="secondary" className="w-full">
                Get Started
              </BubblyButton>
              <BubblyButton variant="secondary">
                <FontAwesomeIcon icon={faDownload} className="mr-2" />
                Download
              </BubblyButton>
            </div>
          </div>

          {/* Success Variant */}
          <div className="ui-card p-5 sm:p-6">
            <h2 className="mb-4 text-xl font-semibold">Success</h2>
            <div className="space-y-4">
              <BubblyButton variant="success">
                Save Changes
              </BubblyButton>
              <BubblyButton variant="success" className="w-full">
                Complete
              </BubblyButton>
              <BubblyButton variant="success">
                <FontAwesomeIcon icon={faCheck} className="mr-2" />
                Confirm
              </BubblyButton>
            </div>
          </div>

          {/* Warning Variant */}
          <div className="ui-card p-5 sm:p-6">
            <h2 className="mb-4 text-xl font-semibold">Warning</h2>
            <div className="space-y-4">
              <BubblyButton variant="warning">
                Proceed
              </BubblyButton>
              <BubblyButton variant="warning" className="w-full">
                Update Now
              </BubblyButton>
              <BubblyButton variant="warning">
                <FontAwesomeIcon icon={faExclamationTriangle} className="mr-2" />
                Warning
              </BubblyButton>
            </div>
          </div>

          {/* Danger Variant */}
          <div className="ui-card p-5 sm:p-6">
            <h2 className="mb-4 text-xl font-semibold">Danger</h2>
            <div className="space-y-4">
              <BubblyButton variant="danger">
                Delete
              </BubblyButton>
              <BubblyButton variant="danger" className="w-full">
                Remove All
              </BubblyButton>
              <BubblyButton variant="danger">
                <FontAwesomeIcon icon={faTrash} className="mr-2" />
                Delete Forever
              </BubblyButton>
            </div>
          </div>

          {/* Disabled States */}
          <div className="ui-card p-5 sm:p-6">
            <h2 className="mb-4 text-xl font-semibold">Disabled</h2>
            <div className="space-y-4">
              <BubblyButton variant="primary" disabled>
                Disabled Primary
              </BubblyButton>
              <BubblyButton variant="secondary" disabled>
                Disabled Secondary
              </BubblyButton>
              <BubblyButton variant="success" disabled>
                Disabled Success
              </BubblyButton>
            </div>
          </div>

        </div>

        <div className="mt-12 text-center">
          <p className="ui-muted mb-4 text-base">
            ✨ Click any button to see tiny star-like bubbles sparkle!
          </p>
          <p className="ui-muted mb-2 text-sm">
            🌟 Features: Subtle hover effects, tiny star bubbles (2-6px), and smooth GSAP animations
          </p>
          <p className="ui-muted break-words text-sm">
            Inspired by the CodePen: https://codepen.io/nourabusoud/pen/ypZzMM
          </p>
        </div>
      </div>
    </main>
  );
};

export default BubblyButtonDemo;
