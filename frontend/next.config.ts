import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // En desarrollo Next bloquea por defecto los recursos internos (`/_next/*`)
  // pedidos desde un origen distinto a `localhost`. Con Docker el servidor
  // escucha en 0.0.0.0 y se accede por 127.0.0.1 o por la IP de la red; sin
  // esta lista la página renderiza pero no hidrata y ningún botón responde.
  allowedDevOrigins: ["localhost", "127.0.0.1", "0.0.0.0", "10.*", "172.*", "192.168.*"],
};

export default nextConfig;
