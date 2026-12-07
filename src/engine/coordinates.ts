import {CameraState, ShakeOffset} from './timeline';

export const CANVAS_WIDTH = 1080;
export const CANVAS_HEIGHT = 1920;
export const VIEWPORT_FOCUS_X = 540;
export const VIEWPORT_FOCUS_Y = 830;

export const WORLD_WIDTH = 1080;
export const WORLD_HEIGHT = 1080;

export function normToWorld(nx: number, ny: number): [number, number] {
  return [nx * WORLD_WIDTH, ny * WORLD_HEIGHT];
}

export function getCameraTransformCss(
  camera: CameraState,
  shake: ShakeOffset
): string {
  const [wx, wy] = normToWorld(camera.x, camera.y);
  const fx = VIEWPORT_FOCUS_X + shake.dx;
  const fy = VIEWPORT_FOCUS_Y + shake.dy;
  const effectiveZoom = camera.zoom * (1 + shake.zoomPunch);
  return `translate(${fx.toFixed(2)}px, ${fy.toFixed(2)}px) rotate(${shake.rotDeg.toFixed(3)}deg) scale(${effectiveZoom.toFixed(4)}) translate(${-wx.toFixed(2)}px, ${-wy.toFixed(2)}px)`;
}
