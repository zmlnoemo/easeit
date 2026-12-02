import { Navigate, Route, Routes } from 'react-router-dom'
import { AppProvider } from './state/app'
import HomePage from './pages/HomePage'
import SetupPage from './pages/SetupPage'
import TrainPage from './pages/TrainPage'
import ReportPage from './pages/ReportPage'
import ReviewPage from './pages/ReviewPage'
import PracticePage from './pages/PracticePage'
import RecordsPage from './pages/RecordsPage'
import AssistPage from './pages/AssistPage'

export default function App() {
  return (
    <AppProvider>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/setup" element={<SetupPage />} />
        <Route path="/train" element={<TrainPage />} />
        <Route path="/report" element={<ReportPage />} />
        <Route path="/review" element={<ReviewPage />} />
        <Route path="/practice" element={<PracticePage />} />
        <Route path="/records" element={<RecordsPage />} />
        <Route path="/assist" element={<AssistPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppProvider>
  )
}