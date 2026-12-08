import React, { useEffect, useMemo, useRef, useState } from 'react';
import { MapPin, Plus } from 'lucide-react';
import { readableId } from './format.js';

function plot(nodes, width, height) {
  const xs = nodes.map((node) => node.location.x_km);
  const ys = nodes.map((node) => node.location.y_km);
  const minX = Math.min(0, ...xs);
  const minY = Math.min(0, ...ys);
  const maxX = Math.max(minX + 5, ...xs);
  const maxY = Math.max(minY + 3, ...ys);
  const scale = Math.min((width - 58) / (maxX - minX), (height - 56) / (maxY - minY));
  const x = (value) => width / 2 + (value - (minX + maxX) / 2) * scale;
  const y = (value) => height / 2 - (value - (minY + maxY) / 2) * scale;
  const positions = new Map();

  for (const node of nodes) {
    const anchorX = x(node.location.x_km);
    const anchorY = y(node.location.y_km);
    let point = { x: anchorX, y: anchorY };
    const clear = ({ x: left, y: top }) => (
      left > 12 && left < width - 12 && top > 12 && top < height - 12
      && [...positions.values()].every((other) => Math.hypot(left - other.x, top - other.y) >= 22)
    );
    for (const radius of [0, 19, 28, 38]) {
      const offsets = radius ? [0, 1, 2, 3, 4, 5, 6, 7] : [0];
      const nearby = offsets.map((offset) => ({
        x: anchorX + radius * Math.cos(offset * Math.PI / 4),
        y: anchorY + radius * Math.sin(offset * Math.PI / 4),
      })).find(clear);
      if (nearby) {
        point = nearby;
        break;
      }
    }
    positions.set(`${node.kind}:${node.id}`, { ...point, anchorX, anchorY });
  }
  return { x, y, scale, minX, minY, maxX, maxY, positions };
}

function drawMap(canvas, width, height, geometry, links, selection, color) {
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);
  const ctx = canvas.getContext('2d');
  ctx.scale(dpr, dpr);
  const { x, y, scale, minX, minY, maxX, maxY, positions } = geometry;

  ctx.strokeStyle = '#e1e9ef';
  ctx.fillStyle = '#647785';
  ctx.font = '10px system-ui';
  ctx.lineWidth = 1;
  const step = scale < 28 ? 2 : 1;
  for (let km = Math.floor(minX / step) * step; km <= maxX; km += step) {
    ctx.beginPath();
    ctx.moveTo(x(km), 10);
    ctx.lineTo(x(km), height - 21);
    ctx.stroke();
    ctx.fillText(`${km}`, x(km) - 3, height - 7);
  }
  for (let km = Math.floor(minY / step) * step; km <= maxY; km += step) {
    ctx.beginPath();
    ctx.moveTo(22, y(km));
    ctx.lineTo(width - 12, y(km));
    ctx.stroke();
    ctx.fillText(`${km}`, 6, y(km) + 3);
  }

  for (const point of positions.values()) {
    if (point.x === point.anchorX && point.y === point.anchorY) continue;
    ctx.beginPath();
    ctx.strokeStyle = '#aebdc8';
    ctx.moveTo(point.anchorX, point.anchorY);
    ctx.lineTo(point.x, point.y);
    ctx.stroke();
  }

  ctx.lineCap = 'round';
  for (const link of links) {
    const from = positions.get(link.from);
    const to = positions.get(link.to);
    const active = selection === link.to || selection === link.from || selection === link.clinician;
    ctx.strokeStyle = link.color ?? color;
    ctx.globalAlpha = active ? 1 : selection ? 0.24 : 0.62;
    ctx.lineWidth = active ? 3 : 1.5;
    ctx.beginPath();
    ctx.moveTo(from.x, from.y);
    ctx.lineTo(to.x, to.y);
    ctx.stroke();
  }
}

export function DispatchMap({ scenario, result, links, selection, onSelect, color, label }) {
  const frame = useRef(null);
  const canvas = useRef(null);
  const [size, setSize] = useState({ width: 0, height: 0 });
  const nodes = useMemo(() => [
    ...scenario.clinicians.map((node) => ({ ...node, kind: 'clinician' })),
    ...scenario.visits.map((node) => ({ ...node, kind: 'visit' })),
  ], [scenario]);
  const geometry = useMemo(
    () => size.width > 58 && size.height > 56 ? plot(nodes, size.width, size.height) : null,
    [nodes, size],
  );
  const assigned = new Set(result.assignments.map(({ candidate }) => candidate.visit_id));
  const segments = useMemo(() => links ?? result.assignments.map(({ candidate }) => ({
    from: `clinician:${candidate.clinician_id}`, to: `visit:${candidate.visit_id}`,
  })), [links, result]);

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      setSize({ width, height });
    });
    observer.observe(frame.current);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (geometry) drawMap(canvas.current, size.width, size.height, geometry, segments, selection, color);
  }, [geometry, size, segments, selection, color]);

  return (
    <div className="map" ref={frame} role="group" aria-label={`${label} dispatch map`}>
      <canvas ref={canvas} aria-hidden="true" />
      <span className="map-caption"><MapPin size={12} aria-hidden="true" /> Synthetic map · km</span>
      {geometry && nodes.map((node) => {
        const key = `${node.kind}:${node.id}`;
        const position = geometry.positions.get(key);
        const clinician = node.kind === 'clinician';
        const covered = assigned.has(node.id);
        const name = node.name ?? readableId(node.id);
        const description = clinician
          ? `${name}${node.inactive ? ', called out' : ''}`
          : `${name}, ${node.priority ? 'high priority, ' : ''}${covered ? 'assigned' : 'unassigned'}`;
        return (
          <button
            key={key}
            type="button"
            className={`map-marker ${clinician ? 'marker-clinician' : covered ? 'marker-assigned' : 'marker-unassigned'} ${node.priority ? 'marker-high' : ''} ${node.inactive ? 'marker-inactive' : ''}`}
            style={{ left: position.x, top: position.y }}
            aria-label={description}
            aria-pressed={selection === key}
            title={description}
            onClick={() => onSelect(key)}
          >
            <span className="marker-glyph">{clinician && <Plus size={11} strokeWidth={3} aria-hidden="true" />}</span>
          </button>
        );
      })}
    </div>
  );
}
