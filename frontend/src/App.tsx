import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { Toaster } from './components/ui/Toaster'
import HomePage from './pages/HomePage'
import InteractionPage from './pages/InteractionPage'

function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-secondary-900">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/interaction" element={<InteractionPage />} />
          <Route path="/interaction/:sessionId" element={<InteractionPage />} />
        </Routes>
        <Toaster />
      </div>
    </BrowserRouter>
  )
}

export default App
