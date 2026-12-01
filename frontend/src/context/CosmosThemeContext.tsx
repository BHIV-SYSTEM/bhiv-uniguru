import React, { createContext, useContext, useState, useEffect } from "react";

export type CosmosTheme = "purple" | "black";

interface CosmosThemeContextType {
  theme: CosmosTheme;
  setTheme: (theme: CosmosTheme) => void;
  toggleTheme: () => void;
}

const CosmosThemeContext = createContext<CosmosThemeContextType | undefined>(undefined);

const THEME_STORAGE_KEY = "uniguru_cosmos_theme";

export const CosmosThemeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [theme, setThemeState] = useState<CosmosTheme>(() => {
    const saved = localStorage.getItem(THEME_STORAGE_KEY);
    return saved === "black" ? "black" : "purple";
  });

  const setTheme = (newTheme: CosmosTheme) => {
    setThemeState(newTheme);
    localStorage.setItem(THEME_STORAGE_KEY, newTheme);
    document.documentElement.setAttribute("data-cosmos-theme", newTheme);
  };

  const toggleTheme = () => {
    setTheme(theme === "purple" ? "black" : "purple");
  };

  useEffect(() => {
    document.documentElement.setAttribute("data-cosmos-theme", theme);
  }, [theme]);

  return (
    <CosmosThemeContext.Provider value={{ theme, setTheme, toggleTheme }}>
      {children}
    </CosmosThemeContext.Provider>
  );
};

export const useCosmosTheme = (): CosmosThemeContextType => {
  const context = useContext(CosmosThemeContext);
  if (!context) {
    throw new Error("useCosmosTheme must be used within a CosmosThemeProvider");
  }
  return context;
};
