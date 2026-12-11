<?php
/**
 * File: joomla-module/mod_health_news/src/Helper/HealthNewsHelper.php
 * @version 1.0.0
 */

declare(strict_types=1);

namespace INatural\Module\HealthNews\Site\Helper;

defined('_JEXEC') or die;

use INatural\Module\HealthNews\Site\Service\HealthNewsEtlService;
use Joomla\CMS\Factory;
use Joomla\CMS\Helper\ModuleHelper;
use Joomla\Database\DatabaseAwareInterface;
use Joomla\Database\DatabaseAwareTrait;
use Joomla\Registry\Registry;
use RuntimeException;
use Throwable;

class HealthNewsHelper implements DatabaseAwareInterface
{
    use DatabaseAwareTrait;

    public const VERSION = '1.0.0';

    /**
     * Entry-point nativo per com_ajax:
     * index.php?option=com_ajax&module=health_news&method=runEtl&format=json&secret=...
     *
     * @return array<string, mixed>
     */
    public function runEtlAjax(): array
    {
        $application = Factory::getApplication();
        $input = $application->getInput();

        $moduleObject = ModuleHelper::getModule('mod_health_news');
        $moduleParams = new Registry($moduleObject->params ?? '');

        $expectedSecret = trim((string) $moduleParams->get('cron_secret', ''));
        $providedSecret = trim((string) $input->getString('secret', ''));

        if ($expectedSecret === '' || !hash_equals($expectedSecret, $providedSecret)) {
            $application->setHeader('status', '403', true);
            return [
                'status' => 'forbidden',
                'helper_version' => self::VERSION,
                'message' => 'Secret ETL mancante o non valido.',
            ];
        }

        $bypassCache = $input->getInt('nocache', 0) === 1;

        try {
            $etlService = new HealthNewsEtlService($this->getDatabase(), $moduleParams);
            $result = $etlService->synchronizeNews($bypassCache);
            $result['helper_version'] = self::VERSION;

            return $result;
        } catch (RuntimeException | Throwable $exception) {
            $application->setHeader('status', '500', true);
            return [
                'status' => 'error',
                'helper_version' => self::VERSION,
                'message' => $exception->getMessage(),
            ];
        }
    }
}
