/** Las dos vistas de la aplicación. La navegación es local (no hay router):
 * el backend no expone rutas distintas y añadir una dependencia de
 * enrutamiento no aportaría nada con solo dos pantallas. */

export type Vista = "inicio" | "historial";
