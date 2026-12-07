import React from 'react';
import {Img, staticFile} from 'remotion';
import {WORLD_HEIGHT, WORLD_WIDTH} from '../engine/coordinates';

interface Props {
  mapId: string;
  mapPatch: string;
}

export const BaseMapLayer: React.FC<Props> = ({mapId, mapPatch}) => {
  return (
    <g>
      <foreignObject x={0} y={0} width={WORLD_WIDTH} height={WORLD_HEIGHT}>
        <Img
          src={staticFile(`assets/maps/${mapId}/${mapPatch}/minimap.svg`)}
          style={{
            width: '100%',
            height: '100%',
            display: 'block',
          }}
        />
      </foreignObject>
    </g>
  );
};
