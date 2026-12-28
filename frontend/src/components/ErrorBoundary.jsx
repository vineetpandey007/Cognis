import { Component } from 'react';
import { Link } from 'react-router-dom';

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="message-page">
          <p className="eyebrow">Cognis</p>
          <h1>Something went wrong.</h1>
          <p>We couldn’t load this page. Return home and try again.</p>
          <Link className="button button-primary" to="/">Go to home</Link>
        </main>
      );
    }
    return this.props.children;
  }
}
