import { createRoot } from 'react-dom/client';
import '@fontsource-variable/atkinson-hyperlegible-next';
import '@fontsource/noto-nastaliq-urdu/arabic-400.css';
import '@fontsource/noto-nastaliq-urdu/arabic-700.css';
import '@fontsource/opendyslexic/latin-400.css';
import '@fontsource/opendyslexic/latin-700.css';
import './styles.css';
import App from './App.jsx';
import { SettingsProvider } from './settings.jsx';

createRoot(document.getElementById('root')).render(<SettingsProvider><App /></SettingsProvider>);
