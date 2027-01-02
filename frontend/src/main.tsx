import '@fontsource/barlow/400.css'
import '@fontsource/barlow/500.css'
import '@fontsource/barlow/600.css'
import '@fontsource/barlow-condensed/500.css'
import '@fontsource/barlow-condensed/600.css'
import '@fontsource/barlow-condensed/700.css'
// Of the HexaCode look. The browser downloads them only if somebody picks it.
import '@fontsource-variable/lexend'
import '@fontsource-variable/manrope'
import '@mantine/core/styles.css'
import '@mantine/dates/styles.css'
import '@mantine/notifications/styles.css'
import './looks.css'
import './global.css'
import './hexacode.css'

import { MantineProvider } from '@mantine/core'
import { DatesProvider } from '@mantine/dates'
import { ModalsProvider } from '@mantine/modals'
import { Notifications, notifications } from '@mantine/notifications'
import { QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { ApiError } from './api'
import App from './App'
import { applyLook, savedLook } from './look'
import { theme } from './theme'

applyLook(savedLook())

const queryClient = new QueryClient({
  // Without this, a page whose data does not arrive stays blank and nobody knows why.
  queryCache: new QueryCache({
    onError: (error, query) => notifications.show({ id: query.queryHash, color: 'red', title: 'No se pudo cargar', message: error.message }),
  }),
  defaultOptions: { queries: {
    staleTime: 15_000, refetchOnWindowFocus: false,
    // Asking again helps when the connection failed, not when the API said no.
    retry: (failures, error) => failures < 1 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
  } },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <MantineProvider theme={theme} defaultColorScheme="auto">
      <DatesProvider settings={{ locale: 'es', firstDayOfWeek: 1 }}>
        <QueryClientProvider client={queryClient}>
          <ModalsProvider labels={{ confirm: 'Confirmar', cancel: 'Volver' }}>
            <Notifications position="top-right" />
            <BrowserRouter>
              <App />
            </BrowserRouter>
          </ModalsProvider>
        </QueryClientProvider>
      </DatesProvider>
    </MantineProvider>
  </StrictMode>,
)
