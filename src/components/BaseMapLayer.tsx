import React from 'react';
import {Img, staticFile} from 'remotion';
import registryJson from '../../public/assets/maps/registry.json';
import {normToWorld, WORLD_HEIGHT, WORLD_WIDTH} from '../engine/coordinates';

interface Props {
  mapId: string;
}

type RegistryMapEntry = {
  sites?: Record<string, [number, number]>;
};

const REGISTRY = registryJson as unknown as {
  maps: Record<string, RegistryMapEntry>;
};

export const BaseMapLayer: React.FC<Props> = ({mapId}) => {
  const sites = REGISTRY.maps[mapId]?.sites ?? {};

  return (
    <g>
      <foreignObject x={0} y={0} width={WORLD_WIDTH} height={WORLD_HEIGHT}>
        <Img
          src={staticFile(`assets/maps/${mapId}/minimap.png`)}
          style={{
            width: '100%',
            height: '100%',
            display: 'block',
          }}
        />
      </foreignObject>

      {/* Crisp vector site letters (A, B, C) anchored to Riot's official site coordinates */}
      {Object.entries(sites).map(([siteName, [nx, ny]]) => {
        const [wx, wy] = normToWorld(nx, ny);
        return (
          <text
            key={siteName}
            x={wx}
            y={wy + 13}
            textAnchor="middle"
            fill="#14191f"
            stroke="rgba(255,255,255,0.22)"
            strokeWidth={1.5}
            paintOrder="stroke"
            fontFamily="Inter, Segoe UI, Arial, sans-serif"
            fontWeight={900}
            fontSize={38}
            opacity={0.78}
          >
            {siteName}
          </text>
        );
      })}
    </g>
  );
};
