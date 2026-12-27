import { render, screen } from '@testing-library/react';
import { PlateText } from './Plate';

it('draws the plates of a sentence and keeps the rest and the elements as they are', () => {
  render(
    <p data-testid="text">
      <PlateText>
        06 FS 102 and 34 A 1234 are in use, 99 FS 102 and room 06 are not. <a href="/x">Try again</a>
      </PlateText>
    </p>,
  );
  expect(screen.getByText('06 FS 102')).toBeInTheDocument();
  expect(screen.getByText('34 A 1234')).toBeInTheDocument();
  expect(screen.queryByText('99 FS 102')).not.toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Try again' })).toBeInTheDocument();
  expect(screen.getByTestId('text')).toHaveTextContent('06 FS 102 and 34 A 1234 are in use, 99 FS 102 and room 06 are not. Try again');
});
