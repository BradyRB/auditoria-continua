import { redirect } from "next/navigation";

export default function Home() {
  // El asistente es el flujo principal del producto: la raíz entra directo al paso 1.
  redirect("/wizard/proyecto");
}
