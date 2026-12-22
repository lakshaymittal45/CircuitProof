declare module "plotly.js-dist-min" {
  interface Layout {
    [key: string]: any;
  }

  const Plotly: {
    newPlot: (
      root: HTMLElement,
      data: any[],
      layout?: Layout,
      config?: Record<string, unknown>,
    ) => Promise<unknown>;
    purge: (root: HTMLElement) => void;
  };

  export default Plotly;
}

