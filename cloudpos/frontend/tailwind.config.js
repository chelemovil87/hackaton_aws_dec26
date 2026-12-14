/** Paleta base: Sandy Brown #FC9F5B, Apricot Cream #FBD1A2, Vanilla Custard #ECE4B7, Pearl Aqua #7DCFB6 y Emerald #33CA7F.
 *  Son tonos pastel: ninguno alcanza 4,5:1 con texto blanco, así que se usan como fondos con texto oscuro
 *  o como elementos decorativos. Los tonos oscuros (khaki, ink, brand, ready...) son derivados del esmeralda
 *  y cumplen WCAG 2.1 AA (ver README). */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        page: '#F6F1D9',      // fondo de la app (Vanilla Custard muy suave)
        paper: '#FDFBF1',     // tarjetas y campos
        cream: '#ECE4B7',     // Vanilla Custard: zonas destacadas
        khaki: '#143A2C',     // barras y texto sobre crema (esmeralda muy oscuro)
        ink: '#1B2A22',       // texto principal
        muted: '#4B5B51',     // texto secundario (6,3:1 sobre la página)
        edge: '#6B7C70',      // bordes de controles
        line: '#DCD2A4',      // separadores decorativos
        straw: '#FBD1A2',     // Apricot Cream
        sage: '#7DCFB6',      // Pearl Aqua
        olive: '#33CA7F',     // Emerald
        sand: { DEFAULT: '#FC9F5B', dark: '#F28C3F' }, // Sandy Brown: acción principal (texto oscuro encima)
        brand: { DEFAULT: '#1E7A4E', dark: '#17623E' }, // verde de estado «en preparación» (texto blanco encima)
        ready: '#1A6B45',
        late: '#A4372A',
        warn: '#8A4A0B',
      },
      fontFamily: {
        display: ['"Archivo Narrow"', '"Arial Narrow"', 'sans-serif'],
        sans: ['"Public Sans"', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
      minHeight: { touch: '2.75rem' },
      minWidth: { touch: '2.75rem' },
    },
  },
  plugins: [],
}
