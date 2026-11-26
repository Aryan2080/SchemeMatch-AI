import React, { useState } from 'react';
import { Header } from './components/Header';
import { Footer } from './components/Footer';
import { LandingPage } from './pages/LandingPage';
import { EligibilityEvaluationPage } from './pages/EligibilityEvaluationPage';
import { SchemeDiscoveryPage } from './pages/SchemeDiscoveryPage';
import { Member1IntegrationHub } from './pages/Member1IntegrationHub';
import { AdminDashboard } from './pages/AdminDashboard';

export const App: React.FC = () => {
  const [currentTab, setCurrentTab] = useState<string>('home');

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900 font-sans antialiased selection:bg-sky-500 selection:text-white">
      <Header currentTab={currentTab} onTabChange={setCurrentTab} />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8">
        {currentTab === 'home' && <LandingPage onNavigate={setCurrentTab} />}
        {currentTab === 'matching' && <EligibilityEvaluationPage onNavigate={setCurrentTab} />}
        {currentTab === 'discovery' && <SchemeDiscoveryPage />}
        {currentTab === 'member1' && <Member1IntegrationHub />}
        {currentTab === 'admin' && <AdminDashboard />}
      </main>

      <Footer />
    </div>
  );
};

export default App;
