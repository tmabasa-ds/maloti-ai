/**
 * Real elevation grids shipped in public/dem/ as little-endian uint16 metres, row 0 = north.
 * Source: AWS Terrain Tiles (Mapzen terrarium), which is SRTM 30 m over southern Africa.
 * Built before every build by scripts/dem/build-dem.mjs.
 */
export interface Dem {
  file: string;
  w: number;
  h: number;
  south: number;
  west: number;
  north: number;
  east: number;
  kmX: number;
  kmY: number;
}

/** The Maloti-Drakensberg, both sides of the Lesotho and South Africa border, 27.5 to 29.95 E, 28.3 to 30.7 S. */
export const REGION: Dem = { file: "/dem/region.bin", w: 288, h: 320, south: -30.7, west: 27.5, north: -28.3, east: 29.95, kmX: 237.38, kmY: 265.37 };

export const DEM_CREDIT = "Elevation data: SRTM via AWS Terrain Tiles";
