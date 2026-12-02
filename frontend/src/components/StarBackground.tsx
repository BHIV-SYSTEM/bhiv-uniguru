"use client";

import React, { useState, useRef, Suspense } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Points, PointMaterial } from "@react-three/drei";
import * as THREE from "three";
import * as random from "maath/random/dist/maath-random.esm";
import { useCosmosTheme } from "../context/CosmosThemeContext";

const StarBackground: React.FC<{ starColor: string }> = ({ starColor }) => {
  const ref = useRef<THREE.Points>(null);
  const [sphere] = useState<Float32Array>(() =>
    random.inSphere(new Float32Array(5000 * 3), { radius: 1.9 })
  );

  useFrame((_state, delta) => {
    if (ref.current) {
      ref.current.rotation.x -= delta / 10;
      ref.current.rotation.y -= delta / 25;
    }
  });

  return (
    <group rotation={[0, 0, Math.PI / 4]}>
      <Points
        ref={ref}
        positions={sphere}
        stride={3}
        frustumCulled
      >
        <PointMaterial
          transparent
          color={starColor}
          size={0.0029}
          sizeAttenuation
          depthWrite={false}
        />
      </Points>
    </group>
  );
};

const StarsCanvas: React.FC = () => {
  const { theme } = useCosmosTheme();

  // Cosmic Purple is signature #1B0725; Black Universe is deep void space #040407
  const backgroundColor = theme === "black" ? "#040407" : "#1B0725";
  const starColor = theme === "black" ? "#e0f2fe" : "#ffffff";

  return (
    <Canvas
      camera={{ position: [0, 0, 1] }}
      style={{
        background: backgroundColor,
        position: "absolute",
        top: 0,
        left: 0,
        width: "100%",
        height: "100%",
        zIndex: 0,
        transition: "background 0.5s ease"
      }}
    >
      <Suspense fallback={null}>
        <StarBackground starColor={starColor} />
      </Suspense>
    </Canvas>
  );
};

export default StarsCanvas;
