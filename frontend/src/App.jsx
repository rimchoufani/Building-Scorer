import { Routes, Route } from 'react-router-dom'
import Landing      from './pages/Landing'
import Questionnaire from './pages/Questionnaire'
import Success      from './pages/Success'

export default function App() {
  return (
    <Routes>
      <Route path="/"            element={<Landing />} />
      <Route path="/questionnaire" element={<Questionnaire />} />
      <Route path="/success"     element={<Success />} />
    </Routes>
  )
}
