import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { WagmiProvider } from "wagmi";

import { Layout } from "./app/Layout";
import { AlertsPage } from "./features/alerts/AlertsPage";
import { AuthProvider } from "./features/auth/AuthProvider";
import { DashboardPage } from "./features/dashboard/DashboardPage";
import { NftPage } from "./features/nft/NftPage";
import { MyOpsPage } from "./features/ops/MyOpsPage";
import { OpsProvider } from "./features/ops/OpsProvider";
import { RolesPage } from "./features/roles/RolesPage";
import { config } from "./lib/wagmi";
import "./styles.css";

const queryClient = new QueryClient({ defaultOptions: { queries: { refetchOnWindowFocus: false, retry: 1 } } });

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <WagmiProvider config={config}>
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <OpsProvider>
          <BrowserRouter>
            <Routes>
              <Route element={<Layout />}>
                <Route index element={<DashboardPage />} />
                <Route path="alerts" element={<AlertsPage />} />
                <Route path="roles" element={<RolesPage />} />
                <Route path="nft" element={<NftPage />} />
                <Route path="me" element={<MyOpsPage />} />
                <Route path="*" element={<DashboardPage />} />
              </Route>
            </Routes>
          </BrowserRouter>
          </OpsProvider>
        </AuthProvider>
      </QueryClientProvider>
    </WagmiProvider>
  </StrictMode>,
);
