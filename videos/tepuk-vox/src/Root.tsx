import React from 'react';
import {Composition} from 'remotion';
import {Tepuk} from './Tepuk';
export const Root: React.FC = () => (
  <Composition id="Tepuk" component={Tepuk} width={1080} height={1920} fps={30} durationInFrames={1077} />
);
